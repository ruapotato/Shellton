"""
Stage 3: DPO (Direct Preference Optimization) training - Version 2
Manually format data to avoid chat template issues.
"""
import json
import torch
from transformers import AutoModelForCausalLM, AutoTokenizer, TrainingArguments
from peft import PeftModel
from trl import DPOTrainer, DPOConfig
from datasets import Dataset


def load_preference_data(train_path="data/preferences_train.jsonl", test_path="data/preferences_test.jsonl"):
    """Load and format preference dataset to match our training format"""

    def load_jsonl(path):
        data = []
        with open(path) as f:
            for line in f:
                data.append(json.loads(line))
        return data

    train_data = load_jsonl(train_path)
    test_data = load_jsonl(test_path)

    print(f"Loaded {len(train_data)} train / {len(test_data)} test preferences")

    # Format as text sequences (not using HF Dataset format to avoid auto-formatting)
    def format_preference(pref):
        """Format preference pair as complete text sequences"""
        prompt_text = pref['prompt']

        # Create the full prompt that matches our training format
        full_prompt = f"""You are a SQL expert. Convert the following natural language query to SQL.

Database Schema:
CREATE VIRTUAL TABLE processes (
    pid INTEGER,
    name TEXT,
    cpu_percent REAL,
    memory_bytes INTEGER,
    status TEXT,
    username TEXT
);

CREATE VIRTUAL TABLE files (
    path TEXT,
    name TEXT,
    size_bytes INTEGER,
    modified_time INTEGER,
    is_directory INTEGER
);

CREATE VIRTUAL TABLE network (
    local_addr TEXT,
    local_port INTEGER,
    remote_addr TEXT,
    remote_port INTEGER,
    status TEXT,
    pid INTEGER
);

Natural Language Query:
{prompt_text}

SQL:"""

        return {
            'prompt': full_prompt,
            'chosen': pref['chosen'],
            'rejected': pref['rejected']
        }

    train_formatted = [format_preference(p) for p in train_data]
    test_formatted = [format_preference(p) for p in test_data]

    # Convert to Dataset
    train_dataset = Dataset.from_dict({
        'prompt': [d['prompt'] for d in train_formatted],
        'chosen': [d['chosen'] for d in train_formatted],
        'rejected': [d['rejected'] for d in train_formatted]
    })

    test_dataset = Dataset.from_dict({
        'prompt': [d['prompt'] for d in test_formatted],
        'chosen': [d['chosen'] for d in test_formatted],
        'rejected': [d['rejected'] for d in test_formatted]
    })

    return train_dataset, test_dataset


def train_dpo(
    model_path="models/qwen3-sql-final",
    base_model="Qwen/Qwen3-0.6B",
    output_dir="models/qwen3-sql-dpo-v2",
    epochs=3,
    batch_size=2,
    learning_rate=5e-5
):
    """Train with DPO"""

    print("=" * 80)
    print("DPO Training v2 - Preference Optimization (No Chat Templates)")
    print("=" * 80)

    device = "cuda" if torch.cuda.is_available() else "cpu"
    print(f"\nDevice: {device}")

    # Load tokenizer
    print(f"\nLoading tokenizer from {model_path}...")
    tokenizer = AutoTokenizer.from_pretrained(model_path, trust_remote_code=True)

    if tokenizer.pad_token is None:
        tokenizer.pad_token = tokenizer.eos_token

    # Remove chat template to prevent auto-formatting
    tokenizer.chat_template = None

    # Load base model
    print(f"\nLoading base model {base_model}...")
    model = AutoModelForCausalLM.from_pretrained(
        base_model,
        torch_dtype=torch.bfloat16 if device == "cuda" else torch.float32,
        device_map="auto" if device == "cuda" else None,
        trust_remote_code=True
    )

    # Load Stage 2 LoRA weights
    print(f"\nLoading Stage 2 weights from {model_path}...")
    model = PeftModel.from_pretrained(model, model_path, is_trainable=True)

    print("Model loaded successfully!")

    # Load reference model (frozen copy for DPO)
    print(f"\nLoading reference model...")
    ref_model = AutoModelForCausalLM.from_pretrained(
        base_model,
        torch_dtype=torch.bfloat16 if device == "cuda" else torch.float32,
        device_map="auto" if device == "cuda" else None,
        trust_remote_code=True
    )
    ref_model = PeftModel.from_pretrained(ref_model, model_path)
    ref_model.eval()

    # Load preference data
    print("\nLoading preference dataset...")
    train_dataset, eval_dataset = load_preference_data()

    # DPO Config with disable_dropout to prevent chat template application
    dpo_config = DPOConfig(
        output_dir=output_dir,
        num_train_epochs=epochs,
        per_device_train_batch_size=batch_size,
        per_device_eval_batch_size=batch_size,
        gradient_accumulation_steps=4,
        learning_rate=learning_rate,
        logging_steps=20,
        eval_strategy="steps",
        eval_steps=100,
        save_steps=100,
        save_total_limit=2,
        fp16=device == "cuda",
        bf16=False,
        load_best_model_at_end=True,
        metric_for_best_model="eval_loss",
        report_to="none",
        remove_unused_columns=False,
        warmup_ratio=0.1,
        # DPO-specific parameters
        beta=0.1,
        max_length=512,
        max_prompt_length=400,
        # Disable auto-formatting
        dataset_num_proc=1,
    )

    # DPO Trainer
    dpo_trainer = DPOTrainer(
        model=model,
        ref_model=ref_model,
        args=dpo_config,
        train_dataset=train_dataset,
        eval_dataset=eval_dataset,
        processing_class=tokenizer,
    )

    print("\n" + "=" * 80)
    print("Starting DPO Training...")
    print("=" * 80)
    print(f"  Training examples: {len(train_dataset)}")
    print(f"  Eval examples: {len(eval_dataset)}")
    print(f"  Epochs: {epochs}")
    print(f"  Batch size: {batch_size}")
    print(f"  Learning rate: {learning_rate}")
    print()

    # Train!
    dpo_trainer.train()

    # Save final model
    print("\nSaving DPO model...")
    dpo_trainer.save_model(output_dir)
    tokenizer.save_pretrained(output_dir)

    print("\n" + "=" * 80)
    print("✅ DPO Training Complete!")
    print("=" * 80)
    print(f"Model saved to: {output_dir}")
    print("\nThe model now prefers correct SQL over incorrect SQL!")

    return dpo_trainer


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="DPO Training v2")
    parser.add_argument('--model', default='models/qwen3-sql-final',
                       help='Stage 2 model path')
    parser.add_argument('--output', default='models/qwen3-sql-dpo-v2',
                       help='Output directory')
    parser.add_argument('--base-model', default='Qwen/Qwen3-0.6B',
                       help='Base model name')
    parser.add_argument('--epochs', type=int, default=3,
                       help='Number of epochs')
    parser.add_argument('--batch-size', type=int, default=2,
                       help='Batch size')
    parser.add_argument('--lr', type=float, default=5e-5,
                       help='Learning rate')

    args = parser.parse_args()

    train_dpo(
        model_path=args.model,
        base_model=args.base_model,
        output_dir=args.output,
        epochs=args.epochs,
        batch_size=args.batch_size,
        learning_rate=args.lr
    )
