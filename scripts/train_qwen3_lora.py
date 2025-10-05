"""
Fine-tune Qwen3-0.6B on Text-to-SQL using LoRA (Parameter-Efficient Fine-Tuning).
This script works with both the HuggingFace dataset and our system dataset.
"""
import json
import torch
from transformers import (
    AutoModelForCausalLM,
    AutoTokenizer,
    TrainingArguments,
    Trainer,
    DataCollatorForLanguageModeling
)
from peft import LoraConfig, get_peft_model, TaskType
from datasets import Dataset
import os


def load_jsonl_dataset(file_path):
    """Load dataset from JSONL file"""
    examples = []
    with open(file_path) as f:
        for line in f:
            examples.append(json.loads(line))
    return examples


def format_for_training(example, tokenizer):
    """
    Format example for causal language modeling.
    Combines prompt + completion with special tokens.
    """
    # For Qwen3, use chat template format
    text = f"{example['prompt']}{example['completion']}<|im_end|>"

    # Tokenize WITHOUT padding - let DataCollator handle it
    tokenized = tokenizer(
        text,
        truncation=True,
        max_length=512,  # Limit for speed
        # No padding here - DataCollator will pad the batch
    )

    # Don't set labels here - DataCollatorForLanguageModeling will handle it
    # by copying input_ids to labels automatically

    return tokenized


def prepare_dataset_for_training(data_path, tokenizer):
    """Load and prepare dataset"""
    print(f"Loading dataset from {data_path}...")
    examples = load_jsonl_dataset(data_path)
    print(f"  Loaded {len(examples)} examples")

    # Create HuggingFace dataset
    dataset = Dataset.from_dict({
        'prompt': [ex['prompt'] for ex in examples],
        'completion': [ex['completion'] for ex in examples]
    })

    # Tokenize
    print("  Tokenizing...")
    tokenized_dataset = dataset.map(
        lambda x: format_for_training(x, tokenizer),
        remove_columns=dataset.column_names,
        desc="Tokenizing"
    )

    return tokenized_dataset


def train_lora_model(
    train_data_path="data/hf_prepared/train.jsonl",
    test_data_path="data/hf_prepared/test.jsonl",
    output_dir="models/qwen3-sql-lora",
    model_name="Qwen/Qwen3-0.6B",
    epochs=3,
    batch_size=4,
    learning_rate=2e-4
):
    """
    Fine-tune Qwen3 using LoRA.

    Args:
        train_data_path: Path to training data JSONL
        test_data_path: Path to test data JSONL
        output_dir: Where to save the model
        model_name: Base model to fine-tune
        epochs: Number of training epochs
        batch_size: Training batch size
        learning_rate: Learning rate
    """
    print("=" * 80)
    print("Qwen3-0.6B LoRA Fine-Tuning for Text-to-SQL")
    print("=" * 80)

    # Check for GPU
    device = "cuda" if torch.cuda.is_available() else "cpu"
    print(f"\nDevice: {device}")
    if device == "cpu":
        print("⚠️  Warning: Training on CPU will be VERY slow!")
        print("   Consider using Google Colab or a GPU instance.")

    # Load tokenizer
    print(f"\nLoading tokenizer from {model_name}...")
    tokenizer = AutoTokenizer.from_pretrained(model_name, trust_remote_code=True)

    # Add padding token if not present
    if tokenizer.pad_token is None:
        tokenizer.pad_token = tokenizer.eos_token

    # Load model
    print(f"Loading model {model_name}...")
    model = AutoModelForCausalLM.from_pretrained(
        model_name,
        torch_dtype=torch.bfloat16 if device == "cuda" else torch.float32,
        device_map="auto" if device == "cuda" else None,
        trust_remote_code=True
    )

    # Configure LoRA
    print("\nConfiguring LoRA...")
    lora_config = LoraConfig(
        task_type=TaskType.CAUSAL_LM,
        r=16,  # LoRA rank
        lora_alpha=32,
        lora_dropout=0.05,
        target_modules=["q_proj", "k_proj", "v_proj", "o_proj"],  # Qwen3 attention modules
        bias="none"
    )

    # Apply LoRA
    model = get_peft_model(model, lora_config)
    model.print_trainable_parameters()

    # Load datasets
    print("\nLoading training data...")
    train_dataset = prepare_dataset_for_training(train_data_path, tokenizer)

    print("Loading test data...")
    eval_dataset = prepare_dataset_for_training(test_data_path, tokenizer)

    # Data collator
    data_collator = DataCollatorForLanguageModeling(
        tokenizer=tokenizer,
        mlm=False  # Causal LM, not masked LM
    )

    # Training arguments
    training_args = TrainingArguments(
        output_dir=output_dir,
        num_train_epochs=epochs,
        per_device_train_batch_size=batch_size,
        per_device_eval_batch_size=batch_size,
        gradient_accumulation_steps=4,  # Effective batch size = 16
        learning_rate=learning_rate,
        warmup_ratio=0.1,
        logging_steps=50,
        eval_strategy="steps",  # Changed from evaluation_strategy
        eval_steps=500,
        save_steps=500,
        save_total_limit=2,
        fp16=device == "cuda",  # Use mixed precision on GPU
        bf16=False,
        load_best_model_at_end=True,
        metric_for_best_model="eval_loss",
        report_to="none",  # Disable wandb/tensorboard for now
        remove_unused_columns=False,
    )

    # Create trainer
    trainer = Trainer(
        model=model,
        args=training_args,
        train_dataset=train_dataset,
        eval_dataset=eval_dataset,
        data_collator=data_collator,
    )

    # Train!
    print("\n" + "=" * 80)
    print("Starting Training...")
    print("=" * 80)
    print(f"  Training examples: {len(train_dataset)}")
    print(f"  Eval examples: {len(eval_dataset)}")
    print(f"  Epochs: {epochs}")
    print(f"  Effective batch size: {batch_size * 4}")
    print(f"  Learning rate: {learning_rate}")
    print()

    trainer.train()

    # Save final model
    print("\nSaving model...")
    trainer.save_model(output_dir)
    tokenizer.save_pretrained(output_dir)

    print("\n" + "=" * 80)
    print("✅ Training Complete!")
    print("=" * 80)
    print(f"Model saved to: {output_dir}")
    print("\nNext steps:")
    print(f"  1. Test the model: python test_trained_model.py {output_dir}")
    print(f"  2. Evaluate accuracy: python evaluate_model.py {output_dir}")

    return trainer


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Fine-tune Qwen3-0.6B for Text-to-SQL")
    parser.add_argument('--train', default='data/hf_prepared/train.jsonl',
                       help='Training data path')
    parser.add_argument('--test', default='data/hf_prepared/test.jsonl',
                       help='Test data path')
    parser.add_argument('--output', default='models/qwen3-sql-lora',
                       help='Output directory')
    parser.add_argument('--epochs', type=int, default=3,
                       help='Number of epochs')
    parser.add_argument('--batch-size', type=int, default=4,
                       help='Batch size')
    parser.add_argument('--lr', type=float, default=2e-4,
                       help='Learning rate')

    args = parser.parse_args()

    # Run training
    train_lora_model(
        train_data_path=args.train,
        test_data_path=args.test,
        output_dir=args.output,
        epochs=args.epochs,
        batch_size=args.batch_size,
        learning_rate=args.lr
    )
