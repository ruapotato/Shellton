"""
Generate preference pairs for DPO training.
For each query, generate multiple SQL candidates and rank by execution success.
"""
import json
import torch
from transformers import AutoModelForCausalLM, AutoTokenizer
from peft import PeftModel
from system_db import SystemDatabase
import random


def load_model(model_path="models/qwen3-sql-final", base_model="Qwen/Qwen3-0.6B"):
    """Load the trained model"""
    print(f"Loading model from {model_path}...")

    tokenizer = AutoTokenizer.from_pretrained(model_path, trust_remote_code=True)

    # Load base model
    model = AutoModelForCausalLM.from_pretrained(
        base_model,
        torch_dtype=torch.bfloat16,
        device_map="auto",
        trust_remote_code=True
    )

    # Load LoRA weights
    model = PeftModel.from_pretrained(model, model_path)
    model.eval()

    return model, tokenizer


def generate_sql_candidates(model, tokenizer, natural_query, schema_description, num_candidates=5):
    """Generate multiple SQL candidates with different sampling"""

    prompt = f"""You are a SQL expert. Convert the following natural language query to SQL.

Database Schema:
{schema_description}

Natural Language Query:
{natural_query}

SQL:"""

    inputs = tokenizer(prompt, return_tensors="pt").to(model.device)

    candidates = []

    # Generate diverse candidates
    for temp in [0.1, 0.3, 0.5, 0.7, 0.9]:
        with torch.no_grad():
            outputs = model.generate(
                **inputs,
                max_new_tokens=150,
                temperature=temp,
                do_sample=True,
                pad_token_id=tokenizer.eos_token_id,
                num_return_sequences=1
            )

        full_response = tokenizer.decode(outputs[0], skip_special_tokens=True)

        if "SQL:" in full_response:
            sql = full_response.split("SQL:")[-1].strip()
        else:
            sql = full_response

        # Clean up
        sql = sql.split('\n')[0].strip()
        if sql and sql not in candidates:
            candidates.append(sql)

    return candidates[:num_candidates]


def test_sql_execution(sql, db):
    """Test if SQL executes successfully and return score"""
    try:
        result = db.execute(sql)

        # Check if it's a valid result
        if isinstance(result, list):
            # Successfully executed and returned results
            return 1.0, len(result)  # Score 1.0 for success
        elif isinstance(result, dict) and result.get('status') == 'success':
            # Executed but no results (e.g., empty query)
            return 0.8, 0  # Score 0.8 for successful execution with no results
        else:
            return 0.0, 0  # Failed
    except Exception as e:
        # Execution failed
        return 0.0, 0


def generate_preference_dataset(num_examples=500):
    """Generate preference pairs from test queries"""

    schema = """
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

CREATE VIRTUAL TABLE system_info (
    metric TEXT,
    value REAL
);
"""

    # Sample queries from our test data
    queries = [
        "show me all processes using more than 1GB of memory",
        "list the top 5 processes by CPU usage",
        "find all Python processes",
        "show network connections on port 8080",
        "list files larger than 100MB",
        "show processes owned by root",
        "find listening ports",
        "show zombie processes",
        "list all network connections",
        "show processes with high CPU usage",
        "find large files in /tmp",
        "show all running processes",
        "list files modified today",
        "show processes using more than 500MB",
        "find all Chrome processes",
        "show processes sorted by memory",
        "list network connections to localhost",
        "show sleeping processes",
        "find files owned by root",
        "list top 10 memory consuming processes",
    ]

    print("Generating preference dataset...")
    print(f"Target: {num_examples} preference pairs")

    model, tokenizer = load_model()
    db = SystemDatabase()

    preferences = []

    for i in range(num_examples):
        # Sample a query
        query = random.choice(queries)

        print(f"\n[{i+1}/{num_examples}] Query: {query}")

        # Generate multiple SQL candidates
        candidates = generate_sql_candidates(model, tokenizer, query, schema, num_candidates=5)

        print(f"  Generated {len(candidates)} candidates")

        # Test each candidate
        scored_candidates = []
        for sql in candidates:
            score, num_results = test_sql_execution(sql, db)
            scored_candidates.append({
                'sql': sql,
                'score': score,
                'num_results': num_results
            })
            print(f"    Score {score:.1f}: {sql[:80]}...")

        # Sort by score
        scored_candidates.sort(key=lambda x: x['score'], reverse=True)

        # Create preference pairs: best vs worst
        if len(scored_candidates) >= 2:
            best = scored_candidates[0]
            worst = scored_candidates[-1]

            # Only create pair if there's a clear difference
            if best['score'] > worst['score']:
                preferences.append({
                    'prompt': query,
                    'chosen': best['sql'],
                    'rejected': worst['sql'],
                    'chosen_score': best['score'],
                    'rejected_score': worst['score']
                })
                print(f"  ✓ Preference pair created (scores: {best['score']:.1f} vs {worst['score']:.1f})")

    print(f"\n✓ Generated {len(preferences)} preference pairs")

    # Save to file
    output_file = "data/preferences.jsonl"
    with open(output_file, 'w') as f:
        for pref in preferences:
            f.write(json.dumps(pref) + '\n')

    print(f"✓ Saved to {output_file}")

    return preferences


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument('--num-examples', type=int, default=500,
                       help='Number of preference pairs to generate')
    args = parser.parse_args()

    generate_preference_dataset(num_examples=args.num_examples)
