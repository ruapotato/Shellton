"""
RL training with SQL syntax validation rewards.
Specifically targets the error patterns we see in v2 model:
- Invalid command flags (free -m vs free -h)
- Hallucinated tables (user table doesn't exist)
- Wrong table selection (shell_commands vs text_processing)
"""
import json
import torch
import torch.nn.functional as F
from transformers import AutoModelForCausalLM, AutoTokenizer
from peft import PeftModel
from tqdm import tqdm
import random
import re


# Define valid schema
VALID_TABLES = {
    'shell_commands': ['command', 'timeout_ms', 'stdout', 'stderr', 'exit_code'],
    'file_operations': ['path', 'operation', 'content', 'destination', 'size_bytes', 'modified', 'exists'],
    'environment': ['name', 'value'],
    'text_processing': ['input', 'operation', 'pattern', 'replacement', 'output']
}

# Common valid commands we want to reinforce
VALID_COMMANDS = {
    'free -h': True,
    'free -m': False,  # Technically valid but we want to prefer -h
    'ip addr': True,
    'netstat -bn': False,  # Model uses this incorrectly
    'whoami': True,
    'df -h': True,
    'ps aux': True,
}


def load_v2_data(split='test'):
    """Load v2 augmented dataset"""
    examples = []
    path = f"data/v2_augmented_100x/{split}.jsonl"

    with open(path) as f:
        for line in f:
            if line.strip():
                examples.append(json.loads(line))

    print(f"Loaded {len(examples)} {split} examples")
    return examples


def validate_sql(sql):
    """
    Validate SQL and return reward signal:
    +1.0: Perfect SQL
    +0.5: Syntactically valid but suboptimal
    -0.5: Wrong table/column
    -1.0: Invalid syntax
    """
    sql = sql.strip()

    # Check for basic SQL syntax
    if not any(keyword in sql.upper() for keyword in ['SELECT', 'INSERT', 'UPDATE', 'DELETE']):
        return -1.0, "No SQL keyword found"

    # Extract table name
    table_match = re.search(r'FROM\s+(\w+)|INTO\s+(\w+)', sql, re.IGNORECASE)
    if not table_match:
        return -1.0, "No table found"

    table = table_match.group(1) or table_match.group(2)

    # Check if table exists
    if table not in VALID_TABLES:
        return -0.5, f"Invalid table: {table}"

    # Extract columns
    valid_cols = VALID_TABLES[table]

    # Check SELECT columns
    if 'SELECT' in sql.upper():
        select_match = re.search(r'SELECT\s+(.*?)\s+FROM', sql, re.IGNORECASE)
        if select_match:
            columns_str = select_match.group(1)
            if columns_str.strip() != '*':
                columns = [c.strip() for c in columns_str.split(',')]
                for col in columns:
                    if col not in valid_cols:
                        return -0.5, f"Invalid column: {col}"

    # Check for command validity in shell_commands
    if table == 'shell_commands':
        command_match = re.search(r"command\s*=\s*['\"]([^'\"]+)['\"]", sql, re.IGNORECASE)
        if command_match:
            command = command_match.group(1)

            # Check against known good/bad commands
            for valid_cmd, is_preferred in VALID_COMMANDS.items():
                if valid_cmd in command:
                    if is_preferred:
                        return 1.0, "Perfect command"
                    else:
                        return 0.5, f"Suboptimal command: prefer alternative to {valid_cmd}"

    return 1.0, "Valid SQL"


def format_prompt(nl_query):
    """Format prompt exactly as in training"""
    return f"<|im_start|>system\nYou are a SQL expert. Convert natural language to SQL queries for the Shellton virtual table system.<|im_end|>\n<|im_start|>user\n{nl_query}<|im_end|>\n<|im_start|>assistant\n"


def generate_sql(model, tokenizer, nl_query, temperature=0.7):
    """Generate SQL from natural language query"""
    prompt = format_prompt(nl_query)

    inputs = tokenizer(prompt, return_tensors='pt').to(model.device)

    with torch.no_grad():
        outputs = model.generate(
            **inputs,
            max_new_tokens=128,
            temperature=temperature,
            do_sample=True,
            pad_token_id=tokenizer.pad_token_id or tokenizer.eos_token_id,
        )

    generated_text = tokenizer.decode(outputs[0], skip_special_tokens=True)

    # Extract SQL - look for the part after the assistant marker
    if "<|im_start|>assistant" in generated_text:
        sql = generated_text.split("<|im_start|>assistant")[-1].strip()
    elif "assistant" in generated_text:
        sql = generated_text.split("assistant")[-1].strip()
    elif nl_query in generated_text:
        sql = generated_text.split(nl_query)[-1].strip()
    else:
        sql = generated_text.strip()

    # Clean up
    sql = sql.strip('\n').strip()
    if sql.lower().startswith('assistant'):
        sql = sql[9:].strip()

    # Take first line only
    sql = sql.split('\n')[0].strip()

    return sql


def compute_policy_gradient_loss(model, tokenizer, nl_query, generated_sql, reward):
    """
    Compute REINFORCE loss: -reward * log_prob(generated_sql | prompt)
    """
    prompt = format_prompt(nl_query)
    full_text = prompt + generated_sql

    # Tokenize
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
    # Normalize by sequence length to avoid bias
    length_normalized_log_prob = sequence_log_prob / max(1, generated_input_ids.shape[1])
    loss = -reward * length_normalized_log_prob

    return loss


def train_rl_v2(
    model_path="models/qwen3-sql-v2-100x",
    base_model="Qwen/Qwen3-0.6B",
    output_dir="models/qwen3-sql-v2-rl",
    epochs=3,
    samples_per_query=3,
    learning_rate=5e-6
):
    """RL training with SQL validation rewards"""

    print("=" * 80)
    print("RL Training v2 - SQL Validation Rewards")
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

    # Load v2 LoRA weights
    print(f"\nLoading v2 weights from {model_path}...")
    model = PeftModel.from_pretrained(model, model_path, is_trainable=True)
    model.train()

    print("Model loaded successfully!")

    # Load data
    print("\nLoading v2 dataset...")
    train_data = load_v2_data('train')
    test_data = load_v2_data('test')

    # Optimizer
    optimizer = torch.optim.AdamW(
        [p for p in model.parameters() if p.requires_grad],
        lr=learning_rate
    )

    # Training loop
    print("\n" + "=" * 80)
    print("Starting RL Training...")
    print("=" * 80)
    print(f"  Training examples: {len(train_data)}")
    print(f"  Test examples: {len(test_data)}")
    print(f"  Epochs: {epochs}")
    print(f"  Samples per query: {samples_per_query}")
    print(f"  Learning rate: {learning_rate}")
    print()

    best_eval_reward = float('-inf')

    for epoch in range(epochs):
        print(f"\nEpoch {epoch + 1}/{epochs}")
        print("-" * 80)

        # Shuffle
        random.shuffle(train_data)

        # Training
        model.train()
        epoch_losses = []
        epoch_rewards = []
        reward_breakdown = {'perfect': 0, 'suboptimal': 0, 'wrong_table': 0, 'invalid': 0}

        pbar = tqdm(train_data[:500], desc="Training")  # Limit to 500 for speed
        for example in pbar:
            nl_query = example['nl_query']
            expected_sql = example['sql']

            batch_losses = []

            # Generate multiple samples
            for _ in range(samples_per_query):
                # Generate SQL
                generated_sql = generate_sql(model, tokenizer, nl_query, temperature=0.7)

                # Validate and get reward
                reward, reason = validate_sql(generated_sql)

                # Track reward breakdown
                if reward == 1.0:
                    reward_breakdown['perfect'] += 1
                elif reward == 0.5:
                    reward_breakdown['suboptimal'] += 1
                elif reward == -0.5:
                    reward_breakdown['wrong_table'] += 1
                else:
                    reward_breakdown['invalid'] += 1

                # Bonus reward if matches expected exactly
                if generated_sql.strip() == expected_sql.strip():
                    reward = 1.0

                # Compute loss
                loss = compute_policy_gradient_loss(model, tokenizer, nl_query, generated_sql, reward)

                batch_losses.append(loss)
                epoch_rewards.append(reward)

            # Backprop
            if batch_losses:
                optimizer.zero_grad()
                batch_loss = torch.stack(batch_losses).mean()
                batch_loss.backward()
                torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
                optimizer.step()

                epoch_losses.append(batch_loss.item())

                # Update progress
                avg_reward = sum(epoch_rewards[-samples_per_query:]) / samples_per_query
                pbar.set_postfix({
                    'loss': f'{batch_loss.item():.4f}',
                    'reward': f'{avg_reward:.2f}'
                })

        # Evaluation
        print("\nEvaluating...")
        model.eval()
        eval_rewards = []
        eval_breakdown = {'perfect': 0, 'suboptimal': 0, 'wrong_table': 0, 'invalid': 0}
        exact_matches = 0

        with torch.no_grad():
            for example in tqdm(test_data, desc="Eval"):
                nl_query = example['nl_query']
                expected_sql = example['sql']

                # Generate SQL (greedy)
                generated_sql = generate_sql(model, tokenizer, nl_query, temperature=0.1)

                # Validate
                reward, reason = validate_sql(generated_sql)
                eval_rewards.append(reward)

                # Track breakdown
                if reward == 1.0:
                    eval_breakdown['perfect'] += 1
                elif reward == 0.5:
                    eval_breakdown['suboptimal'] += 1
                elif reward == -0.5:
                    eval_breakdown['wrong_table'] += 1
                else:
                    eval_breakdown['invalid'] += 1

                # Check exact match
                if generated_sql.strip() == expected_sql.strip():
                    exact_matches += 1

        # Report
        avg_train_loss = sum(epoch_losses) / len(epoch_losses) if epoch_losses else 0
        avg_train_reward = sum(epoch_rewards) / len(epoch_rewards) if epoch_rewards else 0
        avg_eval_reward = sum(eval_rewards) / len(eval_rewards) if eval_rewards else 0

        print(f"\nEpoch {epoch + 1} Results:")
        print(f"  Train Loss: {avg_train_loss:.4f}")
        print(f"  Train Reward: {avg_train_reward:.3f}")
        print(f"  Train Breakdown: {reward_breakdown}")
        print(f"  Eval Reward: {avg_eval_reward:.3f}")
        print(f"  Eval Breakdown: {eval_breakdown}")
        print(f"  Exact Matches: {exact_matches}/{len(test_data)} ({100*exact_matches/len(test_data):.1f}%)")

        # Save best model
        if avg_eval_reward > best_eval_reward:
            best_eval_reward = avg_eval_reward
            print(f"\n  New best model! Saving to {output_dir}...")
            model.save_pretrained(output_dir)
            tokenizer.save_pretrained(output_dir)

    print("\n" + "=" * 80)
    print("✅ RL Training Complete!")
    print("=" * 80)
    print(f"Best eval reward: {best_eval_reward:.3f}")
    print(f"Model saved to: {output_dir}")


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="RL Training v2")
    parser.add_argument('--model', default='models/qwen3-sql-v2-100x',
                       help='v2 model path')
    parser.add_argument('--output', default='models/qwen3-sql-v2-rl',
                       help='Output directory')
    parser.add_argument('--base-model', default='Qwen/Qwen3-0.6B',
                       help='Base model name')
    parser.add_argument('--epochs', type=int, default=3,
                       help='Number of epochs')
    parser.add_argument('--samples', type=int, default=3,
                       help='Samples per query')
    parser.add_argument('--lr', type=float, default=5e-6,
                       help='Learning rate')

    args = parser.parse_args()

    train_rl_v2(
        model_path=args.model,
        base_model=args.base_model,
        output_dir=args.output,
        epochs=args.epochs,
        samples_per_query=args.samples,
        learning_rate=args.lr
    )
