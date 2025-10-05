"""
Create preference dataset from existing data by adding corrupted/wrong SQL examples.
This is faster than generating and testing each query.
"""
import json
import random
from datasets import load_from_disk


def corrupt_sql(sql):
    """Create a plausibly wrong but syntactically similar SQL query"""

    corruptions = [
        # Wrong table names
        lambda s: s.replace('processes', 'process'),
        lambda s: s.replace('files', 'file'),
        lambda s: s.replace('network', 'networks'),

        # Wrong column names
        lambda s: s.replace('memory_bytes', 'memory'),
        lambda s: s.replace('cpu_percent', 'cpu'),
        lambda s: s.replace('size_bytes', 'size'),
        lambda s: s.replace('username', 'user'),

        # Wrong operators
        lambda s: s.replace('>', '<'),
        lambda s: s.replace('DESC', 'ASC'),
        lambda s: s.replace('=', '!='),

        # Wrong numbers (off by 10x)
        lambda s: s.replace('1073741824', '107374182'),  # 1GB -> 100MB
        lambda s: s.replace('104857600', '10485760'),     # 100MB -> 10MB

        # Add unnecessary conditions
        lambda s: s + ' AND 1=1',
        lambda s: s.replace('WHERE', 'WHERE 1=1 AND'),
    ]

    # Apply 1-2 random corruptions
    num_corruptions = random.randint(1, 2)
    corrupted = sql

    for _ in range(num_corruptions):
        corruption = random.choice(corruptions)
        corrupted = corruption(corrupted)

    return corrupted


def create_preference_dataset():
    """Create DPO preference dataset from existing training data"""

    print("Loading existing training data...")
    train_data = load_from_disk("data/prepared/train")

    print(f"Loaded {len(train_data)} examples")

    preferences = []

    for example in train_data:
        prompt = example['prompt']
        correct_sql = example['completion']

        # Create a corrupted version
        wrong_sql = corrupt_sql(correct_sql)

        # Make sure they're different
        if wrong_sql != correct_sql:
            preferences.append({
                'prompt': prompt,
                'chosen': correct_sql,
                'rejected': wrong_sql
            })

    print(f"\n✓ Created {len(preferences)} preference pairs")

    # Split into train/test
    random.shuffle(preferences)
    split_idx = int(len(preferences) * 0.9)

    train_prefs = preferences[:split_idx]
    test_prefs = preferences[split_idx:]

    # Save
    with open('data/preferences_train.jsonl', 'w') as f:
        for pref in train_prefs:
            f.write(json.dumps(pref) + '\n')

    with open('data/preferences_test.jsonl', 'w') as f:
        for pref in test_prefs:
            f.write(json.dumps(pref) + '\n')

    print(f"✓ Saved {len(train_prefs)} train / {len(test_prefs)} test")

    # Show examples
    print("\nExample preference pairs:")
    for i, pref in enumerate(train_prefs[:3], 1):
        print(f"\n[{i}] Prompt: {pref['prompt'][:80]}...")
        print(f"    ✓ Chosen:  {pref['chosen']}")
        print(f"    ✗ Rejected: {pref['rejected']}")

    return train_prefs, test_prefs


if __name__ == "__main__":
    create_preference_dataset()
