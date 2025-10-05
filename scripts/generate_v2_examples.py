"""
Generate training examples for Shellton V2 with expanded virtual tables.
Combines hand-crafted examples with synthetic variations.
"""
import json
import random
from pathlib import Path


# ============================================================================
# HAND-CRAFTED CORE EXAMPLES
# ============================================================================

SHELL_COMMANDS_EXAMPLES = [
    # Basic commands
    ("list all files in current directory", "SELECT stdout FROM shell_commands WHERE command = 'ls -la'"),
    ("show disk usage", "SELECT stdout FROM shell_commands WHERE command = 'df -h'"),
    ("check system uptime", "SELECT stdout FROM shell_commands WHERE command = 'uptime'"),
    ("show current user", "SELECT stdout FROM shell_commands WHERE command = 'whoami'"),
    ("display date and time", "SELECT stdout FROM shell_commands WHERE command = 'date'"),
    ("show memory usage", "SELECT stdout FROM shell_commands WHERE command = 'free -h'"),
    ("list running processes", "SELECT stdout FROM shell_commands WHERE command = 'ps aux'"),
    ("show network interfaces", "SELECT stdout FROM shell_commands WHERE command = 'ip addr'"),
    ("display kernel version", "SELECT stdout FROM shell_commands WHERE command = 'uname -r'"),
    ("show last logged in users", "SELECT stdout FROM shell_commands WHERE command = 'last -n 10'"),

    # Working directory
    ("list files in /tmp", "INSERT INTO shell_commands (command, working_directory) VALUES ('ls', '/tmp')"),
    ("run command in /var/log", "INSERT INTO shell_commands (command, working_directory) VALUES ('pwd', '/var/log')"),
    ("execute in home directory", "INSERT INTO shell_commands (command, working_directory) VALUES ('ls -la', '/home/user')"),
    ("run script in /opt", "INSERT INTO shell_commands (command, working_directory) VALUES ('./script.sh', '/opt')"),

    # With timeout
    ("run command with 5 second timeout", "INSERT INTO shell_commands (command, timeout_ms) VALUES ('sleep 10', 5000)"),
    ("execute with 10 second limit", "INSERT INTO shell_commands (command, timeout_ms) VALUES ('long_running_task', 10000)"),
    ("set 30 second timeout", "INSERT INTO shell_commands (command, timeout_ms) VALUES ('backup.sh', 30000)"),

    # Dry run
    ("test dangerous command without executing", "INSERT INTO shell_commands (command, dry_run) VALUES ('rm -rf /', 1)"),
    ("preview command execution", "INSERT INTO shell_commands (command, dry_run) VALUES ('apt-get upgrade', 1)"),
    ("simulate system update", "INSERT INTO shell_commands (command, dry_run) VALUES ('yum update -y', 1)"),
    ("preview file deletion", "INSERT INTO shell_commands (command, dry_run) VALUES ('rm -rf /tmp/*', 1)"),

    # Output capture
    ("get exit code of last command", "SELECT exit_code FROM shell_commands WHERE command = 'test -f /etc/hosts'"),
    ("check if command succeeded", "SELECT exit_code FROM shell_commands WHERE command = 'ping -c 1 google.com'"),
    ("see error output", "SELECT stderr FROM shell_commands WHERE command = 'cat /nonexistent'"),
    ("get command execution time", "SELECT execution_time_ms FROM shell_commands WHERE command = 'ls -R /'"),
    ("check command output", "SELECT stdout FROM shell_commands WHERE command = 'hostname'"),

    # Pipes and redirects
    ("count files in directory", "INSERT INTO shell_commands (command) VALUES ('ls | wc -l')"),
    ("find large files", "INSERT INTO shell_commands (command) VALUES ('find / -size +100M 2>/dev/null')"),
    ("search system logs", "INSERT INTO shell_commands (command) VALUES ('grep -i error /var/log/syslog')"),
    ("filter running processes", "INSERT INTO shell_commands (command) VALUES ('ps aux | grep python')"),
]

FILE_OPERATIONS_EXAMPLES = [
    # Read operations
    ("read file contents", "SELECT content FROM file_operations WHERE path = '/etc/hostname'"),
    ("show file size", "SELECT size_bytes FROM file_operations WHERE path = '/etc/passwd'"),
    ("check if file exists", "SELECT file_exists FROM file_operations WHERE path = '/tmp/test.txt'"),
    ("get file modification time", "SELECT modified FROM file_operations WHERE path = '/var/log/syslog'"),
    ("view configuration file", "SELECT content FROM file_operations WHERE path = '/etc/nginx/nginx.conf'"),
    ("check file permissions", "SELECT mode FROM file_operations WHERE path = '/usr/bin/sudo'"),
    ("get file creation time", "SELECT created FROM file_operations WHERE path = '/home/user/document.pdf'"),
    ("read log file", "SELECT content FROM file_operations WHERE path = '/var/log/auth.log'"),

    # Write operations
    ("create a new file", "INSERT INTO file_operations (path, operation, content) VALUES ('/tmp/note.txt', 'write', 'Hello World')"),
    ("write data to file", "INSERT INTO file_operations (path, operation, content) VALUES ('/tmp/config.txt', 'write', 'setting=value')"),
    ("append to log file", "INSERT INTO file_operations (path, operation, content) VALUES ('/tmp/app.log', 'append', 'New log entry')"),
    ("save text to file", "INSERT INTO file_operations (path, operation, content) VALUES ('/tmp/output.txt', 'write', 'Processing complete')"),
    ("create config file", "INSERT INTO file_operations (path, operation, content) VALUES ('/etc/app/config.ini', 'write', '[settings]\\nkey=value')"),
    ("append error to log", "INSERT INTO file_operations (path, operation, content) VALUES ('/var/log/errors.log', 'append', 'ERROR: Connection failed')"),

    # Copy/move operations
    ("copy file to backup", "INSERT INTO file_operations (path, operation, destination) VALUES ('/etc/hosts', 'copy', '/tmp/hosts.bak')"),
    ("move file to archive", "INSERT INTO file_operations (path, operation, destination) VALUES ('/tmp/old.txt', 'move', '/archive/old.txt')"),
    ("duplicate configuration", "INSERT INTO file_operations (path, operation, destination) VALUES ('/etc/config.yml', 'copy', '/etc/config.yml.bak')"),
    ("relocate document", "INSERT INTO file_operations (path, operation, destination) VALUES ('/tmp/report.pdf', 'move', '/home/user/reports/')"),
    ("backup database", "INSERT INTO file_operations (path, operation, destination) VALUES ('/var/lib/db.sqlite', 'copy', '/backup/db_$(date +%Y%m%d).sqlite')"),

    # Delete operations
    ("delete temporary file", "INSERT INTO file_operations (path, operation) VALUES ('/tmp/temp.txt', 'delete')"),
    ("remove old backup", "INSERT INTO file_operations (path, operation) VALUES ('/tmp/backup.old', 'delete')"),
    ("clean cache file", "INSERT INTO file_operations (path, operation) VALUES ('/var/cache/app/cache.dat', 'delete')"),
    ("remove log file", "INSERT INTO file_operations (path, operation) VALUES ('/var/log/old.log', 'delete')"),

    # Directory operations
    ("create directory", "INSERT INTO file_operations (path, operation) VALUES ('/tmp/mydir', 'mkdir')"),
    ("check if directory exists", "SELECT is_directory FROM file_operations WHERE path = '/var/log'"),
    ("make project folder", "INSERT INTO file_operations (path, operation) VALUES ('/home/user/projects/newapp', 'mkdir')"),
    ("create nested directories", "INSERT INTO file_operations (path, operation) VALUES ('/opt/apps/data/logs', 'mkdir')"),

    # Permissions
    ("change file permissions to 755", "INSERT INTO file_operations (path, operation, mode) VALUES ('/tmp/script.sh', 'chmod', '755')"),
    ("make file executable", "INSERT INTO file_operations (path, operation, mode) VALUES ('/usr/local/bin/tool', 'chmod', '755')"),
    ("set read-only permissions", "INSERT INTO file_operations (path, operation, mode) VALUES ('/etc/critical.conf', 'chmod', '444')"),
    ("allow write access", "INSERT INTO file_operations (path, operation, mode) VALUES ('/tmp/data.txt', 'chmod', '666')"),
]

ENVIRONMENT_EXAMPLES = [
    # Read operations
    ("show PATH variable", "SELECT value FROM environment WHERE name = 'PATH'"),
    ("get HOME directory", "SELECT value FROM environment WHERE name = 'HOME'"),
    ("check SHELL value", "SELECT value FROM environment WHERE name = 'SHELL'"),
    ("list all environment variables", "SELECT name, value FROM environment"),
    ("find variables starting with PYTHON", "SELECT name, value FROM environment WHERE name LIKE 'PYTHON%'"),

    # Set operations
    ("set environment variable", "INSERT INTO environment (name, value) VALUES ('MY_VAR', 'my_value')"),
    ("set debug flag", "INSERT INTO environment (name, value) VALUES ('DEBUG', '1')"),
    ("configure API endpoint", "INSERT INTO environment (name, value) VALUES ('API_URL', 'https://api.example.com')"),

    # Update operations
    ("update PATH", "UPDATE environment SET value = '/usr/local/bin:/usr/bin:/bin' WHERE name = 'PATH'"),
    ("change variable value", "UPDATE environment SET value = 'new_value' WHERE name = 'MY_VAR'"),
]

TEXT_PROCESSING_EXAMPLES = [
    # Grep operations
    ("find lines with error", "INSERT INTO text_processing (input, operation, pattern) VALUES ('/var/log/syslog', 'grep', 'error')"),
    ("search for pattern in file", "INSERT INTO text_processing (input, operation, pattern) VALUES ('/etc/passwd', 'grep', 'root')"),
    ("case insensitive search", "INSERT INTO text_processing (input, operation, pattern, flags) VALUES ('/tmp/log.txt', 'grep', 'WARNING', 'i')"),

    # Sed operations
    ("replace text in string", "INSERT INTO text_processing (input, operation, pattern, replacement) VALUES ('hello world', 'sed', 'world', 'universe')"),
    ("substitute pattern", "INSERT INTO text_processing (input, operation, pattern, replacement) VALUES ('foo bar baz', 'sed', 'bar', 'qux')"),

    # Sort operations
    ("sort lines alphabetically", "INSERT INTO text_processing (input, operation) VALUES ('zebra\\napple\\nbanana', 'sort')"),
    ("reverse sort", "INSERT INTO text_processing (input, operation, flags) VALUES ('3\\n1\\n2', 'sort', 'r')"),

    # Other operations
    ("get first 10 lines", "INSERT INTO text_processing (input, operation, pattern) VALUES ('/var/log/syslog', 'head', '10')"),
    ("get last 20 lines", "INSERT INTO text_processing (input, operation, pattern) VALUES ('/var/log/syslog', 'tail', '20')"),
    ("count words in file", "INSERT INTO text_processing (input, operation) VALUES ('/tmp/document.txt', 'wc')"),
    ("extract first column", "INSERT INTO text_processing (input, operation, pattern) VALUES ('one two three', 'awk', '1')"),
]

# ============================================================================
# VARIATION TEMPLATES
# ============================================================================

SHELL_COMMAND_VARIATIONS = {
    "list files": ["ls", "ls -l", "ls -la", "ls -lh", "find . -maxdepth 1"],
    "show processes": ["ps aux", "ps -ef", "top -b -n 1"],
    "disk space": ["df -h", "du -sh", "du -h --max-depth=1"],
    "network": ["ip addr", "ifconfig", "netstat -tulpn", "ss -tulpn"],
    "search": ["grep", "find", "locate"],
}

FILE_PATHS = [
    "/etc/hosts", "/etc/hostname", "/etc/passwd", "/etc/group",
    "/tmp/test.txt", "/tmp/config.json", "/tmp/data.csv",
    "/var/log/syslog", "/var/log/auth.log", "/var/log/kern.log",
    "/home/user/file.txt", "/home/user/document.pdf",
]

ENV_VARS = [
    "PATH", "HOME", "USER", "SHELL", "LANG", "PWD",
    "TERM", "EDITOR", "PYTHONPATH", "NODE_PATH",
]

SEARCH_PATTERNS = [
    "error", "warning", "failed", "success", "info",
    "root", "user", "admin", "localhost", "127.0.0.1",
]

# ============================================================================
# SYNTHETIC GENERATION FUNCTIONS
# ============================================================================

def generate_shell_variations():
    """Generate variations of shell command examples"""
    examples = []

    # Command execution patterns
    commands = [
        "echo 'test'", "pwd", "hostname", "date", "uptime",
        "whoami", "id", "groups", "df -h", "free -m",
    ]

    for cmd in commands:
        # Basic execution
        nl = f"execute {cmd}"
        sql = f"INSERT INTO shell_commands (command) VALUES ('{cmd}')"
        examples.append((nl, sql))

        # Get output
        nl = f"get output of {cmd}"
        sql = f"SELECT stdout FROM shell_commands WHERE command = '{cmd}'"
        examples.append((nl, sql))

    return examples


def generate_file_variations():
    """Generate variations of file operation examples"""
    examples = []

    for path in random.sample(FILE_PATHS, min(10, len(FILE_PATHS))):
        # Read operations
        examples.append((
            f"read {path}",
            f"SELECT content FROM file_operations WHERE path = '{path}'"
        ))

        examples.append((
            f"check size of {path}",
            f"SELECT size_bytes FROM file_operations WHERE path = '{path}'"
        ))

        examples.append((
            f"get modification time of {path}",
            f"SELECT modified FROM file_operations WHERE path = '{path}'"
        ))

    # Write operations with content variations
    contents = ["test data", "configuration", "log entry", "Hello World", "status: ok"]
    for i, content in enumerate(contents):
        path = f"/tmp/file{i}.txt"
        examples.append((
            f"write '{content}' to {path}",
            f"INSERT INTO file_operations (path, operation, content) VALUES ('{path}', 'write', '{content}')"
        ))

    return examples


def generate_env_variations():
    """Generate variations of environment variable examples"""
    examples = []

    for var in ENV_VARS:
        examples.append((
            f"show {var}",
            f"SELECT value FROM environment WHERE name = '{var}'"
        ))

        examples.append((
            f"get {var} value",
            f"SELECT value FROM environment WHERE name = '{var}'"
        ))

    # Set operations
    for i in range(5):
        var = f"VAR_{i}"
        value = f"value_{i}"
        examples.append((
            f"set {var} to {value}",
            f"INSERT INTO environment (name, value) VALUES ('{var}', '{value}')"
        ))

    return examples


def generate_text_variations():
    """Generate variations of text processing examples"""
    examples = []

    # Grep variations
    for pattern in SEARCH_PATTERNS:
        for path in random.sample(FILE_PATHS, 2):
            examples.append((
                f"search for {pattern} in {path}",
                f"INSERT INTO text_processing (input, operation, pattern) VALUES ('{path}', 'grep', '{pattern}')"
            ))

    # Sed variations
    replacements = [
        ("old", "new"), ("foo", "bar"), ("test", "prod"),
        ("localhost", "server"), ("error", "warning"),
    ]

    for old, new in replacements:
        examples.append((
            f"replace {old} with {new}",
            f"INSERT INTO text_processing (input, operation, pattern, replacement) VALUES ('sample text', 'sed', '{old}', '{new}')"
        ))

    return examples


def generate_integration_examples():
    """Generate examples that combine multiple tables"""
    examples = []

    # Shell + file combo
    examples.extend([
        (
            "save command output to file",
            "INSERT INTO shell_commands (command) VALUES ('echo hello > /tmp/out.txt')"
        ),
        (
            "count lines in command output",
            "SELECT stdout FROM shell_commands WHERE command = 'wc -l /etc/passwd'"
        ),
    ])

    # File + text processing combo
    examples.extend([
        (
            "find errors in log file",
            "INSERT INTO text_processing (input, operation, pattern) VALUES ('/var/log/syslog', 'grep', 'error')"
        ),
        (
            "count occurrences of word",
            "INSERT INTO text_processing (input, operation, pattern) VALUES ('/tmp/file.txt', 'grep', 'word')"
        ),
    ])

    return examples


# ============================================================================
# MAIN GENERATION
# ============================================================================

def generate_all_examples():
    """Generate complete training dataset"""
    all_examples = []

    # Add hand-crafted examples
    print("Adding hand-crafted examples...")
    all_examples.extend(SHELL_COMMANDS_EXAMPLES)
    all_examples.extend(FILE_OPERATIONS_EXAMPLES)
    all_examples.extend(ENVIRONMENT_EXAMPLES)
    all_examples.extend(TEXT_PROCESSING_EXAMPLES)

    print(f"  Hand-crafted: {len(all_examples)} examples")

    # Add synthetic variations
    print("Generating synthetic variations...")
    all_examples.extend(generate_shell_variations())
    all_examples.extend(generate_file_variations())
    all_examples.extend(generate_env_variations())
    all_examples.extend(generate_text_variations())
    all_examples.extend(generate_integration_examples())

    print(f"  Total: {len(all_examples)} examples")

    # Convert to dataset format
    dataset = []
    for nl_query, sql in all_examples:
        dataset.append({
            "nl_query": nl_query,
            "sql": sql
        })

    # Shuffle
    random.shuffle(dataset)

    # Split train/test (90/10)
    split_idx = int(len(dataset) * 0.9)
    train = dataset[:split_idx]
    test = dataset[split_idx:]

    return train, test


def save_dataset(train, test, output_dir="data/v2_examples"):
    """Save dataset to JSONL files"""
    Path(output_dir).mkdir(parents=True, exist_ok=True)

    train_path = f"{output_dir}/train.jsonl"
    test_path = f"{output_dir}/test.jsonl"

    with open(train_path, 'w') as f:
        for example in train:
            f.write(json.dumps(example) + '\n')

    with open(test_path, 'w') as f:
        for example in test:
            f.write(json.dumps(example) + '\n')

    print(f"\nSaved datasets:")
    print(f"  Train: {train_path} ({len(train)} examples)")
    print(f"  Test: {test_path} ({len(test)} examples)")


if __name__ == "__main__":
    print("=" * 80)
    print("Generating Shellton V2 Training Examples")
    print("=" * 80)
    print()

    train, test = generate_all_examples()
    save_dataset(train, test)

    print("\n" + "=" * 80)
    print("✅ Dataset Generation Complete!")
    print("=" * 80)
    print(f"\nTotal examples: {len(train) + len(test)}")
    print(f"  Train: {len(train)}")
    print(f"  Test: {len(test)}")
    print("\nNext steps:")
    print("  1. Review examples in data/v2_examples/")
    print("  2. Add more hand-crafted examples if needed")
    print("  3. Run training with expanded dataset")
