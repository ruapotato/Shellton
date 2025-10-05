"""
Custom RL training using execution-based rewards.
Reward = +1 for successful SQL execution, -1 for failures.
Uses REINFORCE algorithm (policy gradient).
"""
import json
import torch
import torch.nn.functional as F
from transformers import AutoModelForCausalLM, AutoTokenizer
from peft import PeftModel
from datasets import Dataset
from tqdm import tqdm
import random
from system_db import SystemDatabase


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


def format_prompt(nl_query):
    """Format natural language query as model prompt"""
    return f"""You are a SQL expert. Convert the following natural language query to SQL.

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
{nl_query}

SQL:"""


def generate_sql(model, tokenizer, nl_query, temperature=0.7):
    """Generate SQL from natural language query"""
    prompt = format_prompt(nl_query)

    inputs = tokenizer(prompt, return_tensors='pt').to(model.device)

    with torch.no_grad():
        outputs = model.generate(
            **inputs,
            max_new_tokens=100,
            temperature=temperature,
            do_sample=True,
            pad_token_id=tokenizer.eos_token_id,
            return_dict_in_generate=True,
            output_scores=True
        )

    generated_text = tokenizer.decode(outputs.sequences[0], skip_special_tokens=True)

    # Extract SQL
    if "SQL:" in generated_text:
        sql = generated_text.split("SQL:")[-1].strip()
    else:
        sql = generated_text

    # Clean up - take only first line
    sql = sql.split('\n')[0].strip()

    return sql, outputs


def compute_reward(sql, db):
    """Compute reward based on SQL execution"""
    try:
        result = db.execute(sql)

        # Check if execution was successful
        if isinstance(result, list) or (isinstance(result, dict) and result.get('status') == 'success'):
            return 1.0  # Success!
        else:
            return -1.0  # Failed
    except Exception as e:
        return -1.0  # Execution error


def compute_policy_gradient_loss(model, tokenizer, prompt, generated_sql, reward):
    """
    Compute REINFORCE loss: -reward * log_prob(generated_sql | prompt)
    """
    # Tokenize full sequence
    full_text = prompt + generated_sql
    inputs = tokenizer(full_text, return_tensors='pt').to(model.device)
    prompt_inputs = tokenizer(prompt, return_tensors='pt').to(model.device)

    # Get model outputs
    with torch.cuda.amp.autocast(dtype=torch.bfloat16):
        outputs = model(**inputs)
        logits = outputs.logits

    # Compute log probabilities for generated tokens only
    prompt_len = prompt_inputs['input_ids'].shape[1]
    generated_input_ids = inputs['input_ids'][:, prompt_len:]
    generated_logits = logits[:, prompt_len-1:-1, :]  # Shift for next token prediction

    # Compute log probs
    log_probs = F.log_softmax(generated_logits, dim=-1)

    # Gather log probs for actual generated tokens
    token_log_probs = torch.gather(
        log_probs,
        2,
        generated_input_ids.unsqueeze(-1)
    ).squeeze(-1)

    # Sum log probs (log prob of entire sequence)
    sequence_log_prob = token_log_probs.sum()

    # REINFORCE loss: -reward * log_prob
    loss = -reward * sequence_log_prob

    return loss


def train_rl_custom(
    model_path="models/qwen3-sql-final",
    base_model="Qwen/Qwen3-0.6B",
    output_dir="models/qwen3-sql-rl-custom",
    epochs=3,
    batch_size=4,
    learning_rate=1e-5,
    samples_per_query=3
):
    """Custom RL training with execution rewards"""

    print("=" * 80)
    print("Custom RL Training - Execution-Based Rewards")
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

    # Initialize database for reward computation
    print("\nInitializing system database for rewards...")
    db = SystemDatabase()

    # Load data
    print("\nLoading preference dataset...")
    train_data, test_data = load_preference_data()

    # Extract unique queries
    train_queries = list(set([d['prompt'] for d in train_data]))
    test_queries = list(set([d['prompt'] for d in test_data]))

    print(f"  Unique train queries: {len(train_queries)}")
    print(f"  Unique test queries: {len(test_queries)}")

    # Optimizer
    optimizer = torch.optim.AdamW(
        [p for p in model.parameters() if p.requires_grad],
        lr=learning_rate
    )

    # Training loop
    print("\n" + "=" * 80)
    print("Starting Custom RL Training...")
    print("=" * 80)
    print(f"  Training queries: {len(train_queries)}")
    print(f"  Test queries: {len(test_queries)}")
    print(f"  Epochs: {epochs}")
    print(f"  Samples per query: {samples_per_query}")
    print(f"  Learning rate: {learning_rate}")
    print()

    best_eval_reward = float('-inf')

    for epoch in range(epochs):
        print(f"\nEpoch {epoch + 1}/{epochs}")
        print("-" * 80)

        # Shuffle queries
        random.shuffle(train_queries)

        # Training
        model.train()
        epoch_losses = []
        epoch_rewards = []
        successful_queries = 0
        total_attempts = 0

        pbar = tqdm(train_queries, desc="Training")
        for query_idx, nl_query in enumerate(pbar):
            batch_losses = []

            # Generate multiple samples for this query
            for sample_idx in range(samples_per_query):
                # Generate SQL
                sql, outputs = generate_sql(model, tokenizer, nl_query, temperature=0.7)

                # Compute reward
                reward = compute_reward(sql, db)

                if reward > 0:
                    successful_queries += 1
                total_attempts += 1

                # Compute loss
                prompt = format_prompt(nl_query)
                loss = compute_policy_gradient_loss(model, tokenizer, prompt, sql, reward)

                batch_losses.append(loss)
                epoch_rewards.append(reward)

            # Backprop on batch
            if batch_losses:
                optimizer.zero_grad()
                batch_loss = torch.stack(batch_losses).mean()
                batch_loss.backward()
                torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
                optimizer.step()

                epoch_losses.append(batch_loss.item())

                # Update progress bar
                avg_reward = sum(epoch_rewards[-samples_per_query:]) / samples_per_query
                success_rate = successful_queries / total_attempts if total_attempts > 0 else 0
                pbar.set_postfix({
                    'loss': f'{batch_loss.item():.4f}',
                    'reward': f'{avg_reward:.2f}',
                    'success': f'{success_rate:.2%}'
                })

            # Log every 20 queries
            if (query_idx + 1) % 20 == 0:
                avg_loss = sum(epoch_losses[-20:]) / len(epoch_losses[-20:])
                avg_reward = sum(epoch_rewards[-20*samples_per_query:]) / (20 * samples_per_query)
                print(f"\n  Query {query_idx + 1}: loss={avg_loss:.4f}, reward={avg_reward:.2f}, success={success_rate:.2%}")

        # Evaluation
        print("\nEvaluating...")
        model.eval()
        eval_rewards = []
        eval_successes = 0

        with torch.no_grad():
            for nl_query in tqdm(test_queries, desc="Eval"):
                # Generate SQL (greedy)
                sql, _ = generate_sql(model, tokenizer, nl_query, temperature=0.1)

                # Compute reward
                reward = compute_reward(sql, db)
                eval_rewards.append(reward)

                if reward > 0:
                    eval_successes += 1

        avg_train_loss = sum(epoch_losses) / len(epoch_losses) if epoch_losses else 0
        avg_train_reward = sum(epoch_rewards) / len(epoch_rewards) if epoch_rewards else 0
        avg_eval_reward = sum(eval_rewards) / len(eval_rewards) if eval_rewards else 0
        train_success_rate = successful_queries / total_attempts if total_attempts > 0 else 0
        eval_success_rate = eval_successes / len(test_queries) if test_queries else 0

        print(f"\nEpoch {epoch + 1} Results:")
        print(f"  Train Loss: {avg_train_loss:.4f}")
        print(f"  Train Reward: {avg_train_reward:.3f}")
        print(f"  Train Success Rate: {train_success_rate:.2%} ({successful_queries}/{total_attempts})")
        print(f"  Eval Reward: {avg_eval_reward:.3f}")
        print(f"  Eval Success Rate: {eval_success_rate:.2%} ({eval_successes}/{len(test_queries)})")

        # Save best model
        if avg_eval_reward > best_eval_reward:
            best_eval_reward = avg_eval_reward
            print(f"\n  New best model! Saving to {output_dir}...")
            model.save_pretrained(output_dir)
            tokenizer.save_pretrained(output_dir)

    print("\n" + "=" * 80)
    print("✅ Custom RL Training Complete!")
    print("=" * 80)
    print(f"Best eval reward: {best_eval_reward:.3f}")
    print(f"Model saved to: {output_dir}")


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Custom RL Training")
    parser.add_argument('--model', default='models/qwen3-sql-final',
                       help='Stage 2 model path')
    parser.add_argument('--output', default='models/qwen3-sql-rl-custom',
                       help='Output directory')
    parser.add_argument('--base-model', default='Qwen/Qwen3-0.6B',
                       help='Base model name')
    parser.add_argument('--epochs', type=int, default=3,
                       help='Number of epochs')
    parser.add_argument('--batch-size', type=int, default=4,
                       help='Batch size (samples per query)')
    parser.add_argument('--lr', type=float, default=1e-5,
                       help='Learning rate')
    parser.add_argument('--samples', type=int, default=3,
                       help='Samples per query')

    args = parser.parse_args()

    train_rl_custom(
        model_path=args.model,
        base_model=args.base_model,
        output_dir=args.output,
        epochs=args.epochs,
        batch_size=args.batch_size,
        learning_rate=args.lr,
        samples_per_query=args.samples
    )
