"""
Evaluate the v2 fine-tuned model on test set.
Measures accuracy of SQL generation for new virtual tables.
"""
import json
import torch
from transformers import AutoModelForCausalLM, AutoTokenizer
from peft import PeftModel
from pathlib import Path


def load_model(model_path, base_model="Qwen/Qwen3-0.6B"):
    """Load fine-tuned model"""
    print(f"Loading tokenizer from {model_path}...")
    tokenizer = AutoTokenizer.from_pretrained(model_path, trust_remote_code=True)

    print(f"Loading base model {base_model}...")
    model = AutoModelForCausalLM.from_pretrained(
        base_model,
        torch_dtype=torch.bfloat16,
        device_map="auto",
        trust_remote_code=True
    )

    print(f"Loading LoRA weights from {model_path}...")
    model = PeftModel.from_pretrained(model, model_path)
    model.eval()

    return model, tokenizer


def generate_sql(model, tokenizer, nl_query):
    """Generate SQL from natural language query"""
    prompt = f"<|im_start|>system\nYou are a SQL expert. Convert natural language to SQL queries for the Shellton virtual table system.<|im_end|>\n<|im_start|>user\n{nl_query}<|im_end|>\n<|im_start|>assistant\n"

    inputs = tokenizer(prompt, return_tensors="pt").to(model.device)

    with torch.no_grad():
        outputs = model.generate(
            **inputs,
            max_new_tokens=256,
            temperature=0.1,
            do_sample=False,
            pad_token_id=tokenizer.pad_token_id or tokenizer.eos_token_id
        )

    response = tokenizer.decode(outputs[0], skip_special_tokens=True)

    # Extract SQL - look for the part after the user query
    if "<|im_start|>assistant" in response:
        sql = response.split("<|im_start|>assistant")[-1].strip()
    elif "assistant" in response:
        sql = response.split("assistant")[-1].strip()
    elif nl_query in response:
        sql = response.split(nl_query)[-1].strip()
    else:
        sql = response.strip()

    # Remove any leading newlines or "assistant" text
    sql = sql.strip('\n').strip()
    if sql.lower().startswith('assistant'):
        sql = sql[9:].strip()

    return sql


def normalize_sql(sql):
    """Normalize SQL for comparison"""
    # Remove extra whitespace
    sql = ' '.join(sql.split())
    # Lowercase for case-insensitive comparison
    sql = sql.lower()
    # Remove trailing semicolon
    sql = sql.rstrip(';')
    return sql


def evaluate(model_path, test_file):
    """Evaluate model on test set"""
    print("=" * 80)
    print("Evaluating V2 Model")
    print("=" * 80)
    print()

    # Load model
    model, tokenizer = load_model(model_path)

    # Load test examples
    test_examples = []
    with open(test_file, 'r') as f:
        for line in f:
            if line.strip():
                test_examples.append(json.loads(line))

    print(f"Loaded {len(test_examples)} test examples")
    print()

    # Evaluate
    correct = 0
    total = len(test_examples)
    results = []

    print("Testing examples:")
    print("-" * 80)

    for i, example in enumerate(test_examples):
        nl_query = example['nl_query']
        expected_sql = example['sql']

        # Generate SQL
        predicted_sql = generate_sql(model, tokenizer, nl_query)

        # Normalize for comparison
        expected_norm = normalize_sql(expected_sql)
        predicted_norm = normalize_sql(predicted_sql)

        # Check if correct
        is_correct = expected_norm == predicted_norm

        if is_correct:
            correct += 1
            status = "✓"
        else:
            status = "✗"

        results.append({
            'nl_query': nl_query,
            'expected': expected_sql,
            'predicted': predicted_sql,
            'correct': is_correct
        })

        print(f"{status} [{i+1}/{total}] {nl_query}")
        if not is_correct:
            print(f"  Expected:  {expected_sql}")
            print(f"  Predicted: {predicted_sql}")
        print()

    # Calculate accuracy
    accuracy = (correct / total) * 100

    print("=" * 80)
    print("Results")
    print("=" * 80)
    print(f"Correct: {correct}/{total}")
    print(f"Accuracy: {accuracy:.2f}%")
    print()

    # Show error analysis
    errors = [r for r in results if not r['correct']]
    if errors:
        print(f"\nError Analysis ({len(errors)} errors):")
        print("-" * 80)
        for err in errors:
            print(f"Query: {err['nl_query']}")
            print(f"  Expected:  {err['expected']}")
            print(f"  Predicted: {err['predicted']}")
            print()

    # Save detailed results
    output_file = "v2_evaluation_results.json"
    with open(output_file, 'w') as f:
        json.dump({
            'accuracy': accuracy,
            'correct': correct,
            'total': total,
            'results': results
        }, f, indent=2)

    print(f"Detailed results saved to: {output_file}")

    return accuracy


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Evaluate v2 model")
    parser.add_argument('--model', default='models/qwen3-sql-v2',
                       help='Model path')
    parser.add_argument('--test', default='data/v2_augmented/test.jsonl',
                       help='Test data path')

    args = parser.parse_args()

    evaluate(args.model, args.test)
