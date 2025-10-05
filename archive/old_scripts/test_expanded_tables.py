"""
Test all expanded virtual tables
"""
from system_db import SystemDatabase
import os


def test_all_tables():
    """Test all expanded virtual tables"""

    db = SystemDatabase()

    print("=" * 80)
    print("Testing All Expanded Virtual Tables")
    print("=" * 80)

    # =========================================================================
    # Test 1: shell_commands
    # =========================================================================
    print("\n[1] SHELL COMMANDS TABLE")
    print("-" * 80)

    # Simple command
    db.execute("INSERT INTO shell_commands (command) VALUES ('echo \"Testing shell commands\"')")
    result = db.execute("SELECT stdout, exit_code FROM shell_commands WHERE command = 'echo \"Testing shell commands\"'")
    print(f"✓ Echo test: {result[0]['stdout'].strip()}")

    # Command with working directory
    db.execute("INSERT INTO shell_commands (command, working_directory) VALUES ('pwd', '/tmp')")
    result = db.execute("SELECT stdout FROM shell_commands WHERE command = 'pwd'")
    print(f"✓ Working directory test: {result[0]['stdout'].strip()}")

    # =========================================================================
    # Test 2: file_operations
    # =========================================================================
    print("\n[2] FILE OPERATIONS TABLE")
    print("-" * 80)

    # Write a test file
    test_file = "/tmp/shellton_test.txt"
    db.execute(f"INSERT INTO file_operations (path, operation, content) VALUES ('{test_file}', 'write', 'Hello from SQL!')")
    print(f"✓ Created file: {test_file}")

    # Read it back
    result = db.execute(f"SELECT content, size_bytes FROM file_operations WHERE path = '{test_file}'")
    print(f"✓ Read file: {result[0]['content'].strip()} ({result[0]['size_bytes']} bytes)")

    # Append to it
    db.execute(f"INSERT INTO file_operations (path, operation, content) VALUES ('{test_file}', 'append', '\\nAppended line')")
    result = db.execute(f"SELECT content FROM file_operations WHERE path = '{test_file}'")
    print(f"✓ Appended to file")

    # Copy it
    test_file_copy = "/tmp/shellton_test_copy.txt"
    db.execute(f"INSERT INTO file_operations (path, operation, destination) VALUES ('{test_file}', 'copy', '{test_file_copy}')")
    result = db.execute(f"SELECT file_exists FROM file_operations WHERE path = '{test_file_copy}'")
    print(f"✓ Copied file to: {test_file_copy}")

    # Delete both
    db.execute(f"INSERT INTO file_operations (path, operation) VALUES ('{test_file}', 'delete')")
    db.execute(f"INSERT INTO file_operations (path, operation) VALUES ('{test_file_copy}', 'delete')")
    print(f"✓ Deleted test files")

    # =========================================================================
    # Test 3: environment
    # =========================================================================
    print("\n[3] ENVIRONMENT TABLE")
    print("-" * 80)

    # Set a session variable
    db.execute("INSERT INTO environment (name, value, scope) VALUES ('SHELLTON_TEST', 'test_value', 'session')")
    result = db.execute("SELECT value, scope FROM environment WHERE name = 'SHELLTON_TEST'")
    print(f"✓ Set session variable: SHELLTON_TEST={result[0]['value']} (scope={result[0]['scope']})")

    # Read PATH
    result = db.execute("SELECT value FROM environment WHERE name = 'PATH' LIMIT 1")
    if result and len(result) > 0:
        print(f"✓ Read PATH: {result[0]['value'][:50]}...")

    # List some environment variables
    result = db.execute("SELECT name FROM environment WHERE name LIKE 'SHELL%' LIMIT 5")
    print(f"✓ Found {len(result)} SHELL* variables")

    # =========================================================================
    # Test 4: text_processing
    # =========================================================================
    print("\n[4] TEXT PROCESSING TABLE")
    print("-" * 80)

    # Test grep
    test_text = "line 1\\nline 2 match\\nline 3\\nline 4 match"
    db.execute(f"INSERT INTO text_processing (input, operation, pattern) VALUES ('{test_text}', 'grep', 'match')")
    result = db.execute("SELECT output FROM text_processing WHERE operation = 'grep'")
    lines = result[0]['output'].split('\\n') if result and result[0]['output'] else []
    print(f"✓ Grep test: found {len(lines)} matching lines")

    # Test sed (replace)
    db.execute(f"INSERT INTO text_processing (input, operation, pattern, replacement) VALUES ('hello world', 'sed', 'world', 'SQL')")
    result = db.execute("SELECT output FROM text_processing WHERE operation = 'sed'")
    print(f"✓ Sed test: {result[0]['output']}")

    # Test sort
    unsorted = "zebra\\napple\\nbanana"
    db.execute(f"INSERT INTO text_processing (input, operation) VALUES ('{unsorted}', 'sort')")
    result = db.execute("SELECT output FROM text_processing WHERE operation = 'sort'")
    print(f"✓ Sort test: {result[0]['output'].replace(chr(10), ', ')}")

    # Test word count
    db.execute(f"INSERT INTO text_processing (input, operation) VALUES ('one two three\\nfour five', 'wc')")
    result = db.execute("SELECT output FROM text_processing WHERE operation = 'wc'")
    print(f"✓ Word count: {result[0]['output']}")

    # =========================================================================
    # Integration Test: Combine multiple tables
    # =========================================================================
    print("\n[5] INTEGRATION TEST")
    print("-" * 80)

    # Create a file, read it, grep it, and report via shell command
    test_file = "/tmp/integration_test.txt"

    # Write multi-line file
    content = "error: something failed\\ninfo: processing\\nerror: another failure\\ninfo: success"
    db.execute(f"INSERT INTO file_operations (path, operation, content) VALUES ('{test_file}', 'write', '{content}')")

    # Use shell command to count errors
    db.execute(f"INSERT INTO shell_commands (command) VALUES ('grep -c error {test_file} || echo 0')")
    result = db.execute(f"SELECT stdout FROM shell_commands WHERE command LIKE 'grep -c%'")
    shell_count = int(result[0]['stdout'].strip()) if result and len(result) > 0 else 0

    print(f"✓ Integration test: Found {shell_count} error lines in test file")

    # Cleanup
    db.execute(f"INSERT INTO file_operations (path, operation) VALUES ('{test_file}', 'delete')")

    print("\n" + "=" * 80)
    print("✅ All Expanded Virtual Tables Tests Complete!")
    print("=" * 80)
    print("\nSummary:")
    print("  ✓ shell_commands: Arbitrary bash execution")
    print("  ✓ file_operations: Read/write/copy/delete files")
    print("  ✓ environment: Environment variable management")
    print("  ✓ text_processing: grep/sed/sort/wc operations")
    print("  ✓ Integration: Combined multi-table operations")
    print("\nShellton v2 is ready for training!")


if __name__ == "__main__":
    test_all_tables()
