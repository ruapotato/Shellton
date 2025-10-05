"""
Custom DPO implementation without TRL's DPOTrainer.
Implements DPO loss manually to avoid chat template issues.
"""
import json
import torch
import torch.nn.functional as F
from transformers import AutoModelForCausalLM, AutoTokenizer, TrainingArguments, Trainer
from peft import PeftModel, LoraConfig, get_peft_model
from datasets import Dataset
from torch.utils.data import DataLoader
from tqdm import tqdm


def load_preference_data(train_path="data/preferences_train.jsonl", test_path="data/preferences_test.jsonl"):
    """Load preference dataset"""

    def load_jsonl(path):
        data = []
        with open(path) as f:
            for line in f:
                data.append(json.loads(line))
        return data

    train_data = load_jsonl(train_path)
    test_data = load_jsonl(test_path)

    print(f"Loaded {len(train_data)} train / {len(test_data)} test preferences")

    return train_data, test_data


def format_example(prompt, completion):
    """Format as our standard training format"""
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
{prompt}

SQL:"""

    return full_prompt, completion


def compute_dpo_loss(model, ref_model, batch, tokenizer, beta=0.1):
    """
    Compute DPO loss manually.

    DPO loss = -log(sigmoid(beta * (log_pi_chosen - log_pi_rejected - log_ref_chosen + log_ref_rejected)))
    """
    device = model.device

    # Unpack batch
    chosen_input_ids = batch['chosen_input_ids'].to(device)
    chosen_attention_mask = batch['chosen_attention_mask'].to(device)
    rejected_input_ids = batch['rejected_input_ids'].to(device)
    rejected_attention_mask = batch['rejected_attention_mask'].to(device)

    # Get logits from policy model
    with torch.cuda.amp.autocast(dtype=torch.bfloat16):
        chosen_logits = model(chosen_input_ids, attention_mask=chosen_attention_mask).logits
        rejected_logits = model(rejected_input_ids, attention_mask=rejected_attention_mask).logits

    # Get logits from reference model (frozen)
    with torch.no_grad():
        with torch.cuda.amp.autocast(dtype=torch.bfloat16):
            ref_chosen_logits = ref_model(chosen_input_ids, attention_mask=chosen_attention_mask).logits
            ref_rejected_logits = ref_model(rejected_input_ids, attention_mask=rejected_attention_mask).logits

    # Compute log probabilities
    # Shift so that tokens < n predict n
    chosen_logps = compute_sequence_logprob(chosen_logits, chosen_input_ids, chosen_attention_mask)
    rejected_logps = compute_sequence_logprob(rejected_logits, rejected_input_ids, rejected_attention_mask)
    ref_chosen_logps = compute_sequence_logprob(ref_chosen_logits, chosen_input_ids, chosen_attention_mask)
    ref_rejected_logps = compute_sequence_logprob(ref_rejected_logits, rejected_input_ids, rejected_attention_mask)

    # DPO loss
    pi_logratios = chosen_logps - rejected_logps
    ref_logratios = ref_chosen_logps - ref_rejected_logps
    logits = pi_logratios - ref_logratios

    losses = -F.logsigmoid(beta * logits)

    # Compute accuracy (how often model prefers chosen over rejected)
    accuracy = (logits > 0).float().mean()

    return losses.mean(), accuracy


def compute_sequence_logprob(logits, input_ids, attention_mask):
    """Compute log probability of a sequence"""
    # Shift logits and labels for next token prediction
    shift_logits = logits[:, :-1, :].contiguous()
    shift_labels = input_ids[:, 1:].contiguous()
    shift_mask = attention_mask[:, 1:].contiguous()

    # Compute log probabilities
    log_probs = F.log_softmax(shift_logits, dim=-1)

    # Gather log probs for actual tokens
    token_log_probs = torch.gather(
        log_probs,
        2,
        shift_labels.unsqueeze(-1)
    ).squeeze(-1)

    # Mask and sum
    token_log_probs = token_log_probs * shift_mask
    sequence_log_prob = token_log_probs.sum(dim=1)

    return sequence_log_prob


def train_dpo_custom(
    model_path="models/qwen3-sql-final",
    base_model="Qwen/Qwen3-0.6B",
    output_dir="models/qwen3-sql-dpo-custom",
    epochs=3,
    batch_size=2,
    learning_rate=5e-5,
    beta=0.1
):
    """Custom DPO training without TRL"""

    print("=" * 80)
    print("Custom DPO Training - Manual Implementation")
    print("=" * 80)

    device = "cuda" if torch.cuda.is_available() else "cpu"
    print(f"\nDevice: {device}")

    # Load tokenizer
    print(f"\nLoading tokenizer from {model_path}...")
    tokenizer = AutoTokenizer.from_pretrained(model_path, trust_remote_code=True)

    if tokenizer.pad_token is None:
        tokenizer.pad_token = tokenizer.eos_token

    # Load base model
    print(f"\nLoading base model {base_model}...")
    model = AutoModelForCausalLM.from_pretrained(
        base_model,
        torch_dtype=torch.bfloat16,
        device_map="auto",
        trust_remote_code=True
    )

    # Load Stage 2 LoRA weights
    print(f"\nLoading Stage 2 weights from {model_path}...")
    model = PeftModel.from_pretrained(model, model_path, is_trainable=True)
    model.train()

    print("Model loaded successfully!")

    # Load reference model (frozen)
    print(f"\nLoading reference model...")
    ref_model = AutoModelForCausalLM.from_pretrained(
        base_model,
        torch_dtype=torch.bfloat16,
        device_map="auto",
        trust_remote_code=True
    )
    ref_model = PeftModel.from_pretrained(ref_model, model_path)
    ref_model.eval()
    for param in ref_model.parameters():
        param.requires_grad = False

    # Load data
    print("\nLoading preference dataset...")
    train_data, test_data = load_preference_data()

    # Prepare data
    print("\nTokenizing data...")
    train_batches = prepare_batches(train_data, tokenizer, batch_size)
    test_batches = prepare_batches(test_data, tokenizer, batch_size)

    # Optimizer
    optimizer = torch.optim.AdamW(
        [p for p in model.parameters() if p.requires_grad],
        lr=learning_rate
    )

    # Training loop
    print("\n" + "=" * 80)
    print("Starting Custom DPO Training...")
    print("=" * 80)
    print(f"  Training examples: {len(train_data)}")
    print(f"  Eval examples: {len(test_data)}")
    print(f"  Epochs: {epochs}")
    print(f"  Batch size: {batch_size}")
    print(f"  Learning rate: {learning_rate}")
    print(f"  Beta: {beta}")
    print()

    global_step = 0
    best_eval_loss = float('inf')

    for epoch in range(epochs):
        print(f"\nEpoch {epoch + 1}/{epochs}")
        print("-" * 80)

        # Training
        model.train()
        total_loss = 0
        total_acc = 0

        pbar = tqdm(train_batches, desc="Training")
        for batch_idx, batch in enumerate(pbar):
            optimizer.zero_grad()

            loss, acc = compute_dpo_loss(model, ref_model, batch, tokenizer, beta)

            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            optimizer.step()

            total_loss += loss.item()
            total_acc += acc.item()
            global_step += 1

            pbar.set_postfix({
                'loss': f'{loss.item():.4f}',
                'acc': f'{acc.item():.3f}'
            })

            # Log every 20 steps
            if global_step % 20 == 0:
                avg_loss = total_loss / (batch_idx + 1)
                avg_acc = total_acc / (batch_idx + 1)
                print(f"\n  Step {global_step}: loss={avg_loss:.4f}, acc={avg_acc:.3f}")

        # Evaluation
        model.eval()
        eval_loss = 0
        eval_acc = 0

        print("\nEvaluating...")
        with torch.no_grad():
            for batch in tqdm(test_batches, desc="Eval"):
                loss, acc = compute_dpo_loss(model, ref_model, batch, tokenizer, beta)
                eval_loss += loss.item()
                eval_acc += acc.item()

        eval_loss /= len(test_batches)
        eval_acc /= len(test_batches)

        print(f"\nEpoch {epoch + 1} Results:")
        print(f"  Train Loss: {total_loss / len(train_batches):.4f}")
        print(f"  Train Acc: {total_acc / len(train_batches):.3f}")
        print(f"  Eval Loss: {eval_loss:.4f}")
        print(f"  Eval Acc: {eval_acc:.3f}")

        # Save best model
        if eval_loss < best_eval_loss:
            best_eval_loss = eval_loss
            print(f"\n  New best model! Saving to {output_dir}...")
            model.save_pretrained(output_dir)
            tokenizer.save_pretrained(output_dir)

    print("\n" + "=" * 80)
    print("✅ Custom DPO Training Complete!")
    print("=" * 80)
    print(f"Best eval loss: {best_eval_loss:.4f}")
    print(f"Model saved to: {output_dir}")


def prepare_batches(data, tokenizer, batch_size):
    """Prepare batches from preference data"""
    batches = []

    for i in range(0, len(data), batch_size):
        batch_data = data[i:i + batch_size]

        chosen_texts = []
        rejected_texts = []

        for item in batch_data:
            prompt, chosen = format_example(item['prompt'], item['chosen'])
            _, rejected = format_example(item['prompt'], item['rejected'])

            chosen_texts.append(prompt + chosen)
            rejected_texts.append(prompt + rejected)

        # Tokenize
        chosen_encoded = tokenizer(
            chosen_texts,
            padding=True,
            truncation=True,
            max_length=512,
            return_tensors='pt'
        )

        rejected_encoded = tokenizer(
            rejected_texts,
            padding=True,
            truncation=True,
            max_length=512,
            return_tensors='pt'
        )

        batch = {
            'chosen_input_ids': chosen_encoded['input_ids'],
            'chosen_attention_mask': chosen_encoded['attention_mask'],
            'rejected_input_ids': rejected_encoded['input_ids'],
            'rejected_attention_mask': rejected_encoded['attention_mask']
        }

        batches.append(batch)

    return batches


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Custom DPO Training")
    parser.add_argument('--model', default='models/qwen3-sql-final',
                       help='Stage 2 model path')
    parser.add_argument('--output', default='models/qwen3-sql-dpo-custom',
                       help='Output directory')
    parser.add_argument('--base-model', default='Qwen/Qwen3-0.6B',
                       help='Base model name')
    parser.add_argument('--epochs', type=int, default=3,
                       help='Number of epochs')
    parser.add_argument('--batch-size', type=int, default=2,
                       help='Batch size')
    parser.add_argument('--lr', type=float, default=5e-5,
                       help='Learning rate')
    parser.add_argument('--beta', type=float, default=0.1,
                       help='DPO beta parameter')

    args = parser.parse_args()

    train_dpo_custom(
        model_path=args.model,
        base_model=args.base_model,
        output_dir=args.output,
        epochs=args.epochs,
        batch_size=args.batch_size,
        learning_rate=args.lr,
        beta=args.beta
    )
