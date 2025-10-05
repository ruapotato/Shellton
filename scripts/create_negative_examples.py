"""
Create negative examples from error patterns to help model learn what NOT to do.
Instead of RL, we augment training data with (query, bad_sql) pairs marked as wrong.
"""
import json
from pathlib import Path


def create_negative_examples():
    """Generate negative examples based on common error patterns"""

    negatives = []

    # Error pattern 1: free -m instead of free -h
    negatives.append({
        'nl_query': 'show memory usage',
        'sql_wrong': "SELECT stdout FROM shell_commands WHERE command = 'free -m'",
        'sql_correct': "SELECT stdout FROM shell_commands WHERE command = 'free -h'",
        'error_type': 'wrong_command_flag'
    })

    negatives.append({
        'nl_query': 'display memory usage',
        'sql_wrong': "SELECT stdout FROM shell_commands WHERE command = 'free -m'",
        'sql_correct': "SELECT stdout FROM shell_commands WHERE command = 'free -h'",
        'error_type': 'wrong_command_flag'
    })

    # Error pattern 2: netstat instead of ip addr
    negatives.append({
        'nl_query': 'show network interfaces',
        'sql_wrong': "SELECT stdout FROM shell_commands WHERE command = 'netstat -bn'",
        'sql_correct': "SELECT stdout FROM shell_commands WHERE command = 'ip addr'",
        'error_type': 'wrong_command'
    })

    negatives.append({
        'nl_query': 'display network interfaces',
        'sql_wrong': "SELECT stdout FROM shell_commands WHERE command = 'ls /sys/class/device'",
        'sql_correct': "SELECT stdout FROM shell_commands WHERE command = 'ip addr'",
        'error_type': 'wrong_command'
    })

    # Error pattern 3: Hallucinated "user" table for whoami
    negatives.append({
        'nl_query': 'show current user',
        'sql_wrong': "SELECT username FROM user",
        'sql_correct': "SELECT stdout FROM shell_commands WHERE command = 'whoami'",
        'error_type': 'hallucinated_table'
    })

    negatives.append({
        'nl_query': 'get current user',
        'sql_wrong': "SELECT name FROM user",
        'sql_correct': "SELECT stdout FROM shell_commands WHERE command = 'whoami'",
        'error_type': 'hallucinated_table'
    })

    negatives.append({
        'nl_query': 'display current user',
        'sql_wrong': "SELECT user FROM environment WHERE name = 'USER'",
        'sql_correct': "SELECT stdout FROM shell_commands WHERE command = 'whoami'",
        'error_type': 'wrong_approach'
    })

    # Error pattern 4: Wrong table selection (text_processing vs shell_commands)
    negatives.append({
        'nl_query': 'search system logs',
        'sql_wrong': "INSERT INTO text_processing (input, operation, pattern) VALUES ('/var/log/syslog', 'grep', 'error')",
        'sql_correct': "INSERT INTO shell_commands (command) VALUES ('grep -i error /var/log/syslog')",
        'error_type': 'wrong_table'
    })

    negatives.append({
        'nl_query': 'filter running processes',
        'sql_wrong': "INSERT INTO text_processing (operation, pattern) VALUES ('grep', 'python')",
        'sql_correct': "INSERT INTO shell_commands (command) VALUES ('ps aux | grep python')",
        'error_type': 'wrong_table'
    })

    # Error pattern 5: Generic placeholders
    negatives.append({
        'nl_query': 'replace text in string',
        'sql_wrong': "INSERT INTO text_processing (input, operation) VALUES ('sample text', 'sed')",
        'sql_correct': "INSERT INTO text_processing (input, operation, pattern, replacement) VALUES ('hello world', 'sed', 'world', 'universe')",
        'error_type': 'generic_values'
    })

    # Error pattern 6: Missing required columns
    negatives.append({
        'nl_query': 'execute df -h',
        'sql_wrong': "INSERT INTO shell_commands VALUES ('df -h')",
        'sql_correct': "INSERT INTO shell_commands (command) VALUES ('df -h')",
        'error_type': 'missing_columns'
    })

    # Save as preference dataset format (chosen vs rejected)
    output_dir = Path("data/v2_negative_examples")
    output_dir.mkdir(parents=True, exist_ok=True)

    # Convert to preference format for DPO
    preferences = []
    for neg in negatives:
        preferences.append({
            'prompt': neg['nl_query'],
            'chosen': neg['sql_correct'],
            'rejected': neg['sql_wrong'],
            'error_type': neg['error_type']
        })

    # Save as JSONL
    with open(output_dir / 'negatives.jsonl', 'w') as f:
        for pref in preferences:
            f.write(json.dumps(pref) + '\n')

    print(f"Created {len(preferences)} negative examples")
    print(f"Saved to {output_dir}/negatives.jsonl")

    # Also create augmented training data by mixing with existing
    print("\nMixing with existing v2 training data...")

    # Load existing training data
    existing_train = []
    with open('data/v2_augmented_100x/train.jsonl') as f:
        for line in f:
            if line.strip():
                existing_train.append(json.loads(line))

    print(f"  Loaded {len(existing_train)} existing examples")

    # Expand negative examples with variations
    expanded_negatives = []
    prefixes = ['', 'please ', 'can you ', 'could you ']
    suffixes = ['', ' now', ' please', ' right now']

    for neg in negatives:
        for prefix in prefixes:
            for suffix in suffixes:
                # Only add positive examples to training (we want model to learn correct SQL)
                expanded_negatives.append({
                    'nl_query': prefix + neg['nl_query'] + suffix,
                    'sql': neg['sql_correct']
                })

    print(f"  Expanded to {len(expanded_negatives)} negative-corrected examples")

    # Mix: Keep all existing + add expanded negatives
    mixed = existing_train + expanded_negatives

    # Shuffle
    import random
    random.seed(42)
    random.shuffle(mixed)

    # Save
    output_mixed = Path("data/v2_augmented_100x_negatives")
    output_mixed.mkdir(parents=True, exist_ok=True)

    with open(output_mixed / 'train.jsonl', 'w') as f:
        for ex in mixed:
            f.write(json.dumps(ex) + '\n')

    # Copy test set (unchanged)
    import shutil
    shutil.copy('data/v2_augmented_100x/test.jsonl', output_mixed / 'test.jsonl')

    print(f"  Mixed dataset: {len(mixed)} examples")
    print(f"  Saved to {output_mixed}/")

    return preferences


if __name__ == "__main__":
    create_negative_examples()
    print("\n✅ Negative examples created!")
    print("\nNext: Retrain on augmented dataset with negatives")
