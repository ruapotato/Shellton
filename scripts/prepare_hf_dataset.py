"""
Prepare the gretelai/synthetic_text_to_sql dataset for Qwen3 training.
This is a large, high-quality dataset with 100k+ SQL examples.
"""
from datasets import load_dataset
import random


def format_training_example(example):
    """
    Format HuggingFace dataset example for Qwen3.

    HF format:
    {
        'sql_prompt': 'What is the total number of hospital beds...',
        'sql_context': 'CREATE TABLE Beds ...',
        'sql': 'SELECT State, SUM(Beds) FROM Beds GROUP BY State;',
        'sql_explanation': '...'
    }
    """
    # Create prompt with context (table schemas)
    prompt = f"""You are a SQL expert. Convert the following natural language query to SQL.

Database Schema:
{example['sql_context']}

Natural Language Query:
{example['sql_prompt']}

SQL:"""

    # The completion is just the SQL
    completion = example['sql']

    return {
        'prompt': prompt,
        'completion': completion,
        'domain': example.get('domain', 'general'),
        'complexity': example.get('sql_complexity', 'unknown')
    }


def prepare_hf_dataset(max_train=50000, max_test=5000):
    """
    Load and prepare the gretelai/synthetic_text_to_sql dataset.

    Args:
        max_train: Maximum training examples to use (for speed)
        max_test: Maximum test examples to use
    """
    print("Loading gretelai/synthetic_text_to_sql dataset...")
    print("This may take a few minutes on first run...")

    # Load dataset from HuggingFace
    dataset = load_dataset("gretelai/synthetic_text_to_sql")

    print(f"\nDataset loaded!")
    print(f"  Train: {len(dataset['train'])} examples")

    # Format training data
    print("\nFormatting training examples...")
    train_formatted = []

    # Sample if too large
    train_data = dataset['train']
    if len(train_data) > max_train:
        print(f"  Sampling {max_train} examples from {len(train_data)}")
        indices = random.sample(range(len(train_data)), max_train)
        train_data = train_data.select(indices)

    for example in train_data:
        formatted = format_training_example(example)
        train_formatted.append(formatted)

    # Create test set from train (10% split)
    random.shuffle(train_formatted)
    split_idx = int(len(train_formatted) * 0.9)

    train_final = train_formatted[:split_idx]
    test_final = train_formatted[split_idx:]

    # Limit test set size
    if len(test_final) > max_test:
        test_final = test_final[:max_test]

    print(f"\nDataset prepared:")
    print(f"  Training: {len(train_final)} examples")
    print(f"  Test: {len(test_final)} examples")

    return train_final, test_final


def save_prepared_dataset(train_data, test_data, output_dir="data/hf_prepared"):
    """Save prepared dataset"""
    import os
    import json

    os.makedirs(output_dir, exist_ok=True)

    # Save as JSONL for easy loading
    with open(f"{output_dir}/train.jsonl", 'w') as f:
        for example in train_data:
            f.write(json.dumps(example) + '\n')

    with open(f"{output_dir}/test.jsonl", 'w') as f:
        for example in test_data:
            f.write(json.dumps(example) + '\n')

    print(f"\n✅ Saved to {output_dir}/")
    print(f"   train.jsonl: {len(train_data)} examples")
    print(f"   test.jsonl: {len(test_data)} examples")


def show_samples(data, n=3):
    """Show sample examples"""
    print("\n" + "=" * 80)
    print("Sample Examples")
    print("=" * 80)

    for i, example in enumerate(random.sample(data, min(n, len(data))), 1):
        print(f"\nExample {i}:")
        print(f"Domain: {example['domain']}")
        print(f"Complexity: {example['complexity']}")
        print(f"\nPrompt (truncated):")
        print(example['prompt'][:300] + "...")
        print(f"\nCompletion:")
        print(example['completion'])
        print("-" * 80)


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument('--max-train', type=int, default=50000,
                       help='Max training examples (default: 50000)')
    parser.add_argument('--max-test', type=int, default=5000,
                       help='Max test examples (default: 5000)')
    parser.add_argument('--full', action='store_true',
                       help='Use full 100k dataset (slower)')
    args = parser.parse_args()

    if args.full:
        max_train = 100000
        max_test = 10000
    else:
        max_train = args.max_train
        max_test = args.max_test

    print("=" * 80)
    print("Preparing gretelai/synthetic_text_to_sql Dataset")
    print("=" * 80)

    # Prepare dataset
    train_data, test_data = prepare_hf_dataset(
        max_train=max_train,
        max_test=max_test
    )

    # Save
    save_prepared_dataset(train_data, test_data)

    # Show samples
    show_samples(train_data, n=3)

    print("\n" + "=" * 80)
    print("✅ Dataset Preparation Complete!")
    print("=" * 80)
    print("\nNext steps:")
    print("  1. Run: python train_qwen3_hf.py (to train on this dataset)")
    print("  2. Then: python train_qwen3_system.py (to specialize on our data)")
