"""
Round 2 Hard Negative Mining - Target remaining 11 errors from v2-negatives model.

Error Patterns Identified:
1. Ambiguous "execute with timeout" - model hallucinates command and wrong columns
2. Generic placeholder for "count occurrences" - uses 'hello world' instead of file path
3. Wrong column names - 'substitute' instead of 'replacement'
4. Ambiguous "backup database" - missing source/destination paths
5. Complex SQL syntax errors - wrong table/column references
"""
import json
from pathlib import Path


def create_round2_negatives():
    """Generate Round 2 hard negatives from remaining 11 errors"""

    negatives = []

    # Error Pattern 1: Ambiguous "execute with timeout" (3 errors)
    # Query lacks actual command - model hallucinates and uses wrong columns
    negatives.extend([
        {
            'nl_query': 'execute with 10 second limit',
            'sql': "INSERT INTO shell_commands (command, timeout_ms) VALUES ('long_running_task', 10000)"
        },
        {
            'nl_query': 'run with 5 second timeout',
            'sql': "INSERT INTO shell_commands (command, timeout_ms) VALUES ('background_job', 5000)"
        },
        {
            'nl_query': 'execute with 30 second limit',
            'sql': "INSERT INTO shell_commands (command, timeout_ms) VALUES ('data_sync', 30000)"
        },
        {
            'nl_query': 'run command with 15 second timeout',
            'sql': "INSERT INTO shell_commands (command, timeout_ms) VALUES ('network_check', 15000)"
        },
    ])

    # Error Pattern 2: Generic placeholder for "count occurrences" (2 errors)
    # Model uses 'hello world' placeholder instead of actual file path
    negatives.extend([
        {
            'nl_query': 'count occurrences of word',
            'sql': "INSERT INTO text_processing (input, operation, pattern) VALUES ('/tmp/file.txt', 'grep', 'word')"
        },
        {
            'nl_query': 'count occurrences of error',
            'sql': "INSERT INTO text_processing (input, operation, pattern) VALUES ('/var/log/syslog', 'grep', 'error')"
        },
        {
            'nl_query': 'count matches of pattern',
            'sql': "INSERT INTO text_processing (input, operation, pattern) VALUES ('/tmp/data.log', 'grep', 'pattern')"
        },
        {
            'nl_query': 'find occurrences of text',
            'sql': "INSERT INTO text_processing (input, operation, pattern) VALUES ('/etc/config.conf', 'grep', 'text')"
        },
    ])

    # Error Pattern 3: Wrong column name - 'substitute' instead of 'replacement' (2 errors)
    negatives.extend([
        {
            'nl_query': 'substitute pattern',
            'sql': "INSERT INTO text_processing (input, operation, pattern, replacement) VALUES ('foo bar baz', 'sed', 'bar', 'qux')"
        },
        {
            'nl_query': 'replace text',
            'sql': "INSERT INTO text_processing (input, operation, pattern, replacement) VALUES ('hello world', 'sed', 'world', 'universe')"
        },
        {
            'nl_query': 'substitute word',
            'sql': "INSERT INTO text_processing (input, operation, pattern, replacement) VALUES ('test string here', 'sed', 'string', 'data')"
        },
        {
            'nl_query': 'replace pattern in text',
            'sql': "INSERT INTO text_processing (input, operation, pattern, replacement) VALUES ('foo baz qux', 'sed', 'baz', 'bar')"
        },
    ])

    # Error Pattern 4: Ambiguous "backup database" (3 errors)
    # Model missing source path and destination with timestamp
    negatives.extend([
        {
            'nl_query': 'backup database',
            'sql': "INSERT INTO file_operations (path, operation, destination) VALUES ('/var/lib/db.sqlite', 'copy', '/backup/db_$(date +%Y%m%d).sqlite')"
        },
        {
            'nl_query': 'backup config file',
            'sql': "INSERT INTO file_operations (path, operation, destination) VALUES ('/etc/app/config.yaml', 'copy', '/backup/config_$(date +%Y%m%d).yaml')"
        },
        {
            'nl_query': 'backup data',
            'sql': "INSERT INTO file_operations (path, operation, destination) VALUES ('/var/data/records.db', 'copy', '/backup/records_$(date +%Y%m%d).db')"
        },
        {
            'nl_query': 'create backup of database',
            'sql': "INSERT INTO file_operations (path, operation, destination) VALUES ('/opt/db/main.sqlite', 'copy', '/backup/main_$(date +%Y%m%d).sqlite')"
        },
    ])

    # Error Pattern 5: Complex command output syntax (1 error)
    # "count lines in command output" - model uses wrong SQL syntax
    negatives.extend([
        {
            'nl_query': 'count lines in command output',
            'sql': "SELECT stdout FROM shell_commands WHERE command = 'wc -l /etc/passwd'"
        },
        {
            'nl_query': 'count lines in file',
            'sql': "SELECT stdout FROM shell_commands WHERE command = 'wc -l /var/log/syslog'"
        },
        {
            'nl_query': 'show line count',
            'sql': "SELECT stdout FROM shell_commands WHERE command = 'wc -l /tmp/data.txt'"
        },
        {
            'nl_query': 'get number of lines',
            'sql': "SELECT stdout FROM shell_commands WHERE command = 'wc -l /etc/hosts'"
        },
    ])

    print(f"Created {len(negatives)} base Round 2 negative examples")
    print("\nError pattern breakdown:")
    print("  Ambiguous execute with timeout: 4 examples")
    print("  Generic placeholder (count): 4 examples")
    print("  Wrong column name (substitute): 4 examples")
    print("  Ambiguous backup database: 4 examples")
    print("  Complex command output: 4 examples")

    return negatives


def expand_and_mix_negatives():
    """Expand Round 2 negatives and mix with existing training data"""

    # Generate base negatives
    negatives = create_round2_negatives()

    # Expand with paraphrasing
    expanded = []
    prefixes = ['', 'please ', 'can you ', 'could you ']
    suffixes = ['', ' now', ' please', ' right now', ' for me']

    for neg in negatives:
        # Add original
        expanded.append(neg)

        # Add variations (avoid duplicates)
        base_query = neg['nl_query']

        # Skip if already has modifiers
        if any(p in base_query for p in ['please', 'can you', 'could you', 'for me', ' now', ' right now']):
            continue

        # Add variations
        for prefix in prefixes[:3]:  # First 3 prefixes
            for suffix in suffixes[:3]:  # First 3 suffixes
                if not prefix and not suffix:
                    continue  # Skip original

                new_query = prefix + base_query + suffix
                expanded.append({
                    'nl_query': new_query.strip(),
                    'sql': neg['sql']
                })

    # Deduplicate
    seen = set()
    unique = []
    for example in expanded:
        key = (example['nl_query'], example['sql'])
        if key not in seen:
            seen.add(key)
            unique.append(example)

    print(f"\nExpanded to {len(unique)} Round 2 examples (after deduplication)")

    # Load existing training data (v2_augmented_100x_negatives)
    existing_train = []
    existing_path = Path('data/v2_augmented_100x_negatives/train.jsonl')

    if existing_path.exists():
        with open(existing_path) as f:
            for line in f:
                if line.strip():
                    existing_train.append(json.loads(line))
        print(f"Loaded {len(existing_train)} existing training examples")
    else:
        print("WARNING: Existing training data not found, using only Round 2 negatives")

    # Mix: Keep all existing + add Round 2 negatives
    mixed = existing_train + unique

    # Shuffle
    import random
    random.seed(42)
    random.shuffle(mixed)

    # Save
    output_dir = Path("data/v2_augmented_100x_negatives_round2")
    output_dir.mkdir(parents=True, exist_ok=True)

    with open(output_dir / 'train.jsonl', 'w') as f:
        for ex in mixed:
            f.write(json.dumps(ex) + '\n')

    # Copy test set (unchanged from Round 1)
    import shutil
    test_src = Path('data/v2_augmented_100x_negatives/test.jsonl')
    if test_src.exists():
        shutil.copy(test_src, output_dir / 'test.jsonl')
        print(f"Copied test set from {test_src}")

    print(f"\n{'=' * 80}")
    print("✅ Round 2 Dataset Created!")
    print(f"{'=' * 80}")
    print(f"  Training examples: {len(mixed)}")
    print(f"  New Round 2 examples: {len(unique)}")
    print(f"  Existing examples: {len(existing_train)}")
    print(f"  Output: {output_dir}/")

    return mixed


if __name__ == "__main__":
    print("=" * 80)
    print("Round 2 Hard Negative Mining")
    print("=" * 80)
    print()

    mixed_data = expand_and_mix_negatives()

    print()
    print("Next: Prepare data and retrain Stage 2")
    print("  python3 prepare_100x_negatives_round2_data.py")
    print("  python3 train_stage2.py --stage1 models/qwen3-sql-stage1 \\")
    print("      --train data/v2_prepared_100x_negatives_round2/train \\")
    print("      --test data/v2_prepared_100x_negatives_round2/test \\")
    print("      --output models/qwen3-sql-v2-negatives-round2 \\")
    print("      --epochs 5 --batch-size 4 --lr 1e-4")
