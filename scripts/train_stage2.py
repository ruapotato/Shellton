"""
Stage 2: Fine-tune Stage 1 model on system-specific dataset.
Loads the LoRA model from Stage 1 and continues training on system queries.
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
from peft import PeftModel, LoraConfig, get_peft_model
from datasets import load_from_disk
import os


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


def train_stage2(
    stage1_model_path="models/qwen3-sql-stage1",
    train_data_path="data/prepared/train",
    test_data_path="data/prepared/test",
    output_dir="models/qwen3-sql-final",
    base_model="Qwen/Qwen3-0.6B",
    epochs=5,
    batch_size=4,
    learning_rate=1e-4
):
    """
    Stage 2: Fine-tune Stage 1 model on system dataset.

    Args:
        stage1_model_path: Path to Stage 1 LoRA model
        train_data_path: Path to system training data
        test_data_path: Path to system test data
        output_dir: Where to save the final model
        base_model: Base Qwen model name
        epochs: Number of training epochs
        batch_size: Training batch size
        learning_rate: Learning rate (lower than Stage 1)
    """
    print("=" * 80)
    print("Stage 2: Fine-tuning on System Dataset")
    print("=" * 80)

    # Check for GPU
    device = "cuda" if torch.cuda.is_available() else "cpu"
    print(f"\nDevice: {device}")
    if device == "cpu":
        print("⚠️  Warning: Training on CPU will be VERY slow!")

    # Load tokenizer
    print(f"\nLoading tokenizer from {stage1_model_path}...")
    tokenizer = AutoTokenizer.from_pretrained(stage1_model_path, trust_remote_code=True)

    # Add padding token if not present
    if tokenizer.pad_token is None:
        tokenizer.pad_token = tokenizer.eos_token

    # Load base model
    print(f"\nLoading base model {base_model}...")
    model = AutoModelForCausalLM.from_pretrained(
        base_model,
        torch_dtype=torch.bfloat16 if device == "cuda" else torch.float32,
        device_map="auto" if device == "cuda" else None,
        trust_remote_code=True
    )

    # Load Stage 1 LoRA weights
    print(f"\nLoading Stage 1 LoRA weights from {stage1_model_path}...")
    model = PeftModel.from_pretrained(model, stage1_model_path, is_trainable=True)

    print("Stage 1 model loaded successfully!")
    trainable = sum(p.numel() for p in model.parameters() if p.requires_grad)
    total = sum(p.numel() for p in model.parameters())
    print(f"  Trainable params: {trainable:,}")
    print(f"  All params: {total:,}")
    print(f"  Trainable %: {100 * trainable / total:.4f}")

    # Load datasets (Arrow format)
    print(f"\nLoading system training data from {train_data_path}...")
    train_dataset = load_from_disk(train_data_path)
    print(f"  Loaded {len(train_dataset)} examples")

    print(f"\nLoading system test data from {test_data_path}...")
    eval_dataset = load_from_disk(test_data_path)
    print(f"  Loaded {len(eval_dataset)} examples")

    # Tokenize datasets
    print("\nTokenizing datasets...")
    train_dataset = train_dataset.map(
        lambda x: format_for_training(x, tokenizer),
        remove_columns=train_dataset.column_names,
        desc="Tokenizing training data"
    )

    eval_dataset = eval_dataset.map(
        lambda x: format_for_training(x, tokenizer),
        remove_columns=eval_dataset.column_names,
        desc="Tokenizing eval data"
    )

    # Data collator
    data_collator = DataCollatorForLanguageModeling(
        tokenizer=tokenizer,
        mlm=False  # Causal LM, not masked LM
    )

    # Training arguments (adjusted for Stage 2)
    training_args = TrainingArguments(
        output_dir=output_dir,
        num_train_epochs=epochs,
        per_device_train_batch_size=batch_size,
        per_device_eval_batch_size=batch_size,
        gradient_accumulation_steps=4,  # Effective batch size = 16
        learning_rate=learning_rate,  # Lower LR for fine-tuning
        warmup_ratio=0.1,
        logging_steps=50,
        eval_strategy="steps",
        eval_steps=200,  # More frequent eval on smaller dataset
        save_steps=200,
        save_total_limit=2,
        fp16=device == "cuda",  # Use mixed precision on GPU
        bf16=False,
        load_best_model_at_end=True,
        metric_for_best_model="eval_loss",
        report_to="none",  # Disable wandb/tensorboard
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
    print("Starting Stage 2 Training...")
    print("=" * 80)
    print(f"  Training examples: {len(train_dataset)}")
    print(f"  Eval examples: {len(eval_dataset)}")
    print(f"  Epochs: {epochs}")
    print(f"  Effective batch size: {batch_size * 4}")
    print(f"  Learning rate: {learning_rate}")
    print()

    trainer.train()

    # Save final model
    print("\nSaving final model...")
    trainer.save_model(output_dir)
    tokenizer.save_pretrained(output_dir)

    print("\n" + "=" * 80)
    print("✅ Stage 2 Training Complete!")
    print("=" * 80)
    print(f"Final model saved to: {output_dir}")
    print("\nYour model is now specialized for system administration queries!")
    print("\nNext steps:")
    print(f"  1. Test the model on system queries")
    print(f"  2. Integrate with system_db.py for full NL shell")

    return trainer


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Stage 2: Fine-tune on system dataset")
    parser.add_argument('--stage1', default='models/qwen3-sql-stage1',
                       help='Stage 1 model path')
    parser.add_argument('--train', default='data/prepared/train',
                       help='Training data path (Arrow format)')
    parser.add_argument('--test', default='data/prepared/test',
                       help='Test data path (Arrow format)')
    parser.add_argument('--output', default='models/qwen3-sql-final',
                       help='Output directory')
    parser.add_argument('--base-model', default='Qwen/Qwen3-0.6B',
                       help='Base model name')
    parser.add_argument('--epochs', type=int, default=5,
                       help='Number of epochs')
    parser.add_argument('--batch-size', type=int, default=4,
                       help='Batch size')
    parser.add_argument('--lr', type=float, default=1e-4,
                       help='Learning rate (lower than Stage 1)')

    args = parser.parse_args()

    # Run Stage 2 training
    train_stage2(
        stage1_model_path=args.stage1,
        train_data_path=args.train,
        test_data_path=args.test,
        output_dir=args.output,
        base_model=args.base_model,
        epochs=args.epochs,
        batch_size=args.batch_size,
        learning_rate=args.lr
    )
