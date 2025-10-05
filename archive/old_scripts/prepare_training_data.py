"""
Prepare the synthetic dataset for Qwen3-0.6B training.
Converts JSONL to HuggingFace format with proper prompts.
"""
import json
from datasets import Dataset
import random


def format_prompt(nl_query: str) -> str:
    """
    Format natural language query as Qwen3 prompt.
    Using non-thinking mode for SQL generation.
    """
    return f"""You are a SQL expert. Convert the following natural language query to SQL.

Natural Language: {nl_query}

SQL:"""


def load_and_prepare_dataset(input_file="data/enhanced_queries.jsonl", test_split=0.1):
    """
    Load JSONL dataset and prepare for training.

    Returns:
        train_dataset, test_dataset (HuggingFace Dataset objects)
    """
    print(f"Loading dataset from {input_file}...")

    # Load JSONL
    examples = []
    with open(input_file) as f:
        for line in f:
            data = json.loads(line)
            examples.append({
                'prompt': format_prompt(data['input']),
                'completion': data['output'],
                'source': data.get('source', 'synthetic')
            })

    print(f"Loaded {len(examples)} examples")

    # Shuffle
    random.shuffle(examples)

    # Split train/test
    split_idx = int(len(examples) * (1 - test_split))
    train_examples = examples[:split_idx]
    test_examples = examples[split_idx:]

    print(f"Split: {len(train_examples)} train, {len(test_examples)} test")

    # Convert to HuggingFace datasets
    train_dataset = Dataset.from_dict({
        'prompt': [ex['prompt'] for ex in train_examples],
        'completion': [ex['completion'] for ex in train_examples],
        'source': [ex['source'] for ex in train_examples]
    })

    test_dataset = Dataset.from_dict({
        'prompt': [ex['prompt'] for ex in test_examples],
        'completion': [ex['completion'] for ex in test_examples],
        'source': [ex['source'] for ex in test_examples]
    })

    return train_dataset, test_dataset


def save_datasets(train_dataset, test_dataset, output_dir="data/prepared"):
    """Save datasets for later use"""
    import os
    os.makedirs(output_dir, exist_ok=True)

    train_dataset.save_to_disk(f"{output_dir}/train")
    test_dataset.save_to_disk(f"{output_dir}/test")

    print(f"\nSaved datasets to {output_dir}/")
    print(f"  Train: {len(train_dataset)} examples")
    print(f"  Test: {len(test_dataset)} examples")


def show_samples(dataset, n=3):
    """Show sample examples from dataset"""
    print("\nSample examples:")
    print("=" * 80)

    for i in random.sample(range(len(dataset)), min(n, len(dataset))):
        example = dataset[i]
        print(f"\nExample {i+1}:")
        print(f"Prompt:\n{example['prompt']}")
        print(f"\nCompletion:\n{example['completion']}")
        print("-" * 80)


if __name__ == "__main__":
    # Load and prepare
    train_ds, test_ds = load_and_prepare_dataset(
        input_file="data/enhanced_queries.jsonl",
        test_split=0.1
    )

    # Save
    save_datasets(train_ds, test_ds)

    # Show samples
    show_samples(train_ds, n=3)

    print("\n✅ Dataset preparation complete!")
    print("\nNext: Run train_model.py to fine-tune Qwen3-0.6B")
