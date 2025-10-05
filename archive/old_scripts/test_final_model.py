"""
Test the final trained model on system queries.
"""
import torch
from transformers import AutoModelForCausalLM, AutoTokenizer
from peft import PeftModel


def load_model(model_path="models/qwen3-sql-dpo-custom", base_model="Qwen/Qwen3-0.6B"):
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


def generate_sql(model, tokenizer, natural_query, schema_description):
    """Generate SQL from natural language query"""

    # Format prompt similar to training
    prompt = f"""You are a SQL expert. Convert the following natural language query to SQL.

Database Schema:
{schema_description}

Natural Language Query:
{natural_query}

SQL:"""

    # Tokenize
    inputs = tokenizer(prompt, return_tensors="pt").to(model.device)

    # Generate
    with torch.no_grad():
        outputs = model.generate(
            **inputs,
            max_new_tokens=150,
            temperature=0.1,
            do_sample=False,
            pad_token_id=tokenizer.eos_token_id
        )

    # Decode
    full_response = tokenizer.decode(outputs[0], skip_special_tokens=True)

    # Extract just the SQL (everything after "SQL:")
    if "SQL:" in full_response:
        sql = full_response.split("SQL:")[-1].strip()
    else:
        sql = full_response

    return sql


def test_model():
    """Test the model on various queries"""

    # System database schema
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
"""

    # Test queries
    test_queries = [
        "show me all processes using more than 1GB of memory",
        "list the top 5 processes by CPU usage",
        "find all Python processes",
        "show network connections on port 8080",
        "list files larger than 100MB",
        "show processes owned by root",
        "find listening ports",
        "show zombie processes",
    ]

    print("=" * 80)
    print("Testing Final Model on System Queries")
    print("=" * 80)

    model, tokenizer = load_model()

    print("\n" + "=" * 80)
    print("Running Test Queries")
    print("=" * 80)

    for i, query in enumerate(test_queries, 1):
        print(f"\n[{i}] Query: {query}")
        print("-" * 80)

        sql = generate_sql(model, tokenizer, query, schema)

        print(f"Generated SQL:")
        print(f"  {sql}")
        print()


if __name__ == "__main__":
    test_model()
