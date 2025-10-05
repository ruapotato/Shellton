"""
Create preference pairs for DPO training from model errors.
Format: (prompt, chosen_response, rejected_response)
"""
import json
from pathlib import Path


def create_dpo_preferences():
    """Generate preference pairs from remaining error patterns"""

    preferences = []

    # Error pattern 1: Generic placeholder values
    # Model uses "hello world" instead of actual query values
    preferences.extend([
        {
            'prompt': 'count occurrences of word',
            'chosen': "INSERT INTO text_processing (input, operation, pattern) VALUES ('/tmp/file.txt', 'grep', 'word')",
            'rejected': "INSERT INTO text_processing (input, operation, pattern) VALUES ('hello world', 'count', 'world')"
        },
        {
            'prompt': 'count occurrences of word for me',
            'chosen': "INSERT INTO text_processing (input, operation, pattern) VALUES ('/tmp/file.txt', 'grep', 'word')",
            'rejected': "SELECT count(*) FROM text_processing WHERE operation = 'count'"
        },
        {
            'prompt': 'substitute pattern',
            'chosen': "INSERT INTO text_processing (input, operation, pattern, replacement) VALUES ('foo bar baz', 'sed', 'bar', 'qux')",
            'rejected': "INSERT INTO text_processing (input, pattern, replacement) VALUES ('hello world', 'world', 'universe')"
        },
        {
            'prompt': 'substitute pattern for me',
            'chosen': "INSERT INTO text_processing (input, operation, pattern, replacement) VALUES ('foo bar baz', 'sed', 'bar', 'qux')",
            'rejected': "INSERT INTO text_processing (input, pattern, substitute) VALUES ('hello world', 'world', 'universe')"
        },
        {
            'prompt': 'replace text in string',
            'chosen': "INSERT INTO text_processing (input, operation, pattern, replacement) VALUES ('hello world', 'sed', 'world', 'universe')",
            'rejected': "INSERT INTO text_processing (input, operation) VALUES ('sample text', 'sed')"
        },
    ])

    # Error pattern 2: Wrong column names
    # Model uses 'substitute' instead of 'replacement'
    preferences.extend([
        {
            'prompt': 'substitute pattern',
            'chosen': "INSERT INTO text_processing (input, operation, pattern, replacement) VALUES ('foo bar baz', 'sed', 'bar', 'qux')",
            'rejected': "INSERT INTO text_processing (input, pattern, replacement) VALUES ('hello world', 'world', 'universe')"
        },
        {
            'prompt': 'execute with 10 second limit',
            'chosen': "INSERT INTO shell_commands (command, timeout_ms) VALUES ('long_running_task', 10000)",
            'rejected': "INSERT INTO shell_commands (command, working_directory, environment_variables) VALUES ('sudo chmod +x script.sh', '/home/user/data', ['DEBUG=1'])"
        },
        {
            'prompt': 'execute with 10 second limit right now',
            'chosen': "INSERT INTO shell_commands (command, timeout_ms) VALUES ('long_running_task', 10000)",
            'rejected': "INSERT INTO shell_commands (command, working_directory, environment_variables) VALUES ('sudo chmod +S /etc/hosts', '/etc/hosts', ['DEBUG', 'ERROR'])"
        },
        {
            'prompt': 'execute with 10 second limit now',
            'chosen': "INSERT INTO shell_commands (command, timeout_ms) VALUES ('long_running_task', 10000)",
            'rejected': "INSERT INTO shell_commands (command, working_directory, environment_variables) VALUES ('sudo chmod +S /etc/hosts', '/etc/hosts', ['DEBUG', 'RESTART'])"
        },
    ])

    # Error pattern 3: Ambiguous queries - model needs to infer from context
    preferences.extend([
        {
            'prompt': 'backup database',
            'chosen': "INSERT INTO file_operations (path, operation, destination) VALUES ('/var/lib/db.sqlite', 'copy', '/backup/db_$(date +%Y%m%d).sqlite')",
            'rejected': "INSERT INTO file_operations (path, operation) VALUES ('/var/log/syslog', 'backup')"
        },
        {
            'prompt': 'backup database right now',
            'chosen': "INSERT INTO file_operations (path, operation, destination) VALUES ('/var/lib/db.sqlite', 'copy', '/backup/db_$(date +%Y%m%d).sqlite')",
            'rejected': "INSERT INTO file_operations (path, operation) VALUES ('/var/log/syslog', 'copy')"
        },
        {
            'prompt': 'backup database now',
            'chosen': "INSERT INTO file_operations (path, operation, destination) VALUES ('/var/lib/db.sqlite', 'copy', '/backup/db_$(date +%Y%m%d).sqlite')",
            'rejected': "INSERT INTO file_operations (path, operation) VALUES ('/var/log/syslog', 'backup')"
        },
        {
            'prompt': 'count lines in command output',
            'chosen': "SELECT stdout FROM shell_commands WHERE command = 'wc -l /etc/passwd'",
            'rejected': "SELECT count(*) FROM stdout FOR SYSTEM CALL WHERE command = 'ls -l /tmp'"
        },
    ])

    # Expand with paraphrasing
    expanded = []
    prefixes = ['', 'please ', 'can you ', 'could you ']
    suffixes = ['', ' please', ' for me', ' now', ' right now']

    for pref in preferences:
        # Add original
        expanded.append(pref)

        # Add variations (but don't expand already-expanded versions)
        base_prompt = pref['prompt']

        # Skip if already has modifiers
        if any(p in base_prompt for p in ['please', 'can you', 'could you', 'for me', ' now', ' right now']):
            continue

        # Add a few variations
        for prefix in prefixes[:2]:  # Only first 2 prefixes
            for suffix in suffixes[:2]:  # Only first 2 suffixes
                if not prefix and not suffix:
                    continue  # Skip original

                new_prompt = prefix + base_prompt + suffix
                expanded.append({
                    'prompt': new_prompt.strip(),
                    'chosen': pref['chosen'],
                    'rejected': pref['rejected']
                })

    # Deduplicate
    seen = set()
    unique = []
    for pref in expanded:
        key = (pref['prompt'], pref['chosen'], pref['rejected'])
        if key not in seen:
            seen.add(key)
            unique.append(pref)

    print(f"Created {len(unique)} preference pairs")

    # Split into train/test (90/10)
    import random
    random.seed(42)
    random.shuffle(unique)

    split_idx = int(0.9 * len(unique))
    train_prefs = unique[:split_idx]
    test_prefs = unique[split_idx:]

    # Save
    output_dir = Path("data/dpo_preferences")
    output_dir.mkdir(parents=True, exist_ok=True)

    for split, data in [('train', train_prefs), ('test', test_prefs)]:
        output_file = output_dir / f"{split}.jsonl"
        with open(output_file, 'w') as f:
            for pref in data:
                f.write(json.dumps(pref) + '\n')
        print(f"  {split}: {len(data)} examples → {output_file}")

    return train_prefs, test_prefs


if __name__ == "__main__":
    print("=" * 80)
    print("Creating DPO Preference Pairs")
    print("=" * 80)
    print()

    train_prefs, test_prefs = create_dpo_preferences()

    print()
    print("=" * 80)
    print("✅ Preference Pairs Created!")
    print("=" * 80)
    print(f"\nTrain: {len(train_prefs)} pairs")
    print(f"Test: {len(test_prefs)} pairs")
    print("\nNext: Run DPO training on v2-negatives model")
    print("  python3 train_dpo_v3.py --model models/qwen3-sql-v2-negatives")
