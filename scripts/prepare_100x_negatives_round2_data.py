"""
Prepare Round 2 dataset (with both Round 1 + Round 2 hard negatives) for training.
Convert JSONL to Arrow format with prompt/completion structure.
"""
import json
from datasets import Dataset
from pathlib import Path


def prepare_round2_data():
    """Prepare Round 2 dataset for training"""

    input_dir = Path("data/v2_augmented_100x_negatives_round2")
    output_dir = Path("data/v2_prepared_100x_negatives_round2")
    output_dir.mkdir(parents=True, exist_ok=True)

    for split in ['train', 'test']:
        print(f"\nPreparing {split} split...")

        # Load JSONL
        examples = []
        input_file = input_dir / f"{split}.jsonl"

        with open(input_file, 'r') as f:
            for line in f:
                if line.strip():
                    examples.append(json.loads(line))

        print(f"  Loaded {len(examples)} examples from {input_file}")

        # Convert to prompt/completion format
        formatted = []
        for example in examples:
            nl_query = example['nl_query']
            sql = example['sql']

            # Format as instruction-following task
            prompt = f"<|im_start|>system\nYou are a SQL expert. Convert natural language to SQL queries for the Shellton virtual table system.<|im_end|>\n<|im_start|>user\n{nl_query}<|im_end|>\n<|im_start|>assistant\n"
            completion = sql

            formatted.append({
                'prompt': prompt,
                'completion': completion
            })

        # Create HuggingFace Dataset
        dataset = Dataset.from_list(formatted)

        # Save in Arrow format
        output_path = output_dir / split
        dataset.save_to_disk(str(output_path))

        print(f"  Saved {len(dataset)} examples to {output_path}")

    print("\n" + "=" * 80)
    print("✅ Round 2 Data Preparation Complete!")
    print("=" * 80)
    print(f"\nPrepared data saved to: {output_dir}/")
    print("\nNext: Train Round 2 model")
    print("  python3 train_stage2.py \\")
    print("      --stage1 models/qwen3-sql-stage1 \\")
    print("      --train data/v2_prepared_100x_negatives_round2/train \\")
    print("      --test data/v2_prepared_100x_negatives_round2/test \\")
    print("      --output models/qwen3-sql-v2-negatives-round2 \\")
    print("      --epochs 5 --batch-size 4 --lr 1e-4")


if __name__ == "__main__":
    prepare_round2_data()
