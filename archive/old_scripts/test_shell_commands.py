"""
Test shell_commands virtual table
"""
from system_db import SystemDatabase


def test_shell_commands():
    """Test shell command execution via SQL"""

    db = SystemDatabase()

    print("=" * 80)
    print("Testing Shell Commands Virtual Table")
    print("=" * 80)

    # Test 1: Simple command
    print("\n[1] Simple echo command")
    print("-" * 80)
    result = db.execute("""
        INSERT INTO shell_commands (command)
        VALUES ('echo "Hello from SQL!"')
    """)
    print(f"Insert result: {result}")

    # Read back result
    result = db.execute("""
        SELECT command, stdout, stderr, exit_code, execution_time_ms
        FROM shell_commands
        WHERE command = 'echo "Hello from SQL!"'
    """)
    print(f"Result: {result}")

    # Test 2: List files
    print("\n[2] List current directory")
    print("-" * 80)
    db.execute("INSERT INTO shell_commands (command) VALUES ('ls -la | head -n 5')")
    result = db.execute("""
        SELECT command, stdout, exit_code
        FROM shell_commands
        WHERE command = 'ls -la | head -n 5'
    """)
    print(f"Exit code: {result[0]['exit_code']}")
    print(f"Output:\n{result[0]['stdout']}")

    # Test 3: Command with error
    print("\n[3] Command that fails")
    print("-" * 80)
    db.execute("INSERT INTO shell_commands (command) VALUES ('this-command-does-not-exist')")
    result = db.execute("""
        SELECT command, stderr, exit_code
        FROM shell_commands
        WHERE command = 'this-command-does-not-exist'
    """)
    print(f"Exit code: {result[0]['exit_code']}")
    print(f"Error:\n{result[0]['stderr'][:200]}")

    # Test 4: Dry run mode
    print("\n[4] Dry run mode")
    print("-" * 80)
    db.execute("INSERT INTO shell_commands (command, dry_run) VALUES ('rm -rf /', 1)")
    result = db.execute("""
        SELECT command, stdout, exit_code, dry_run
        FROM shell_commands
        WHERE command = 'rm -rf /'
    """)
    print(f"Dry run: {result[0]['dry_run']}")
    print(f"Output: {result[0]['stdout']}")
    print(f"Exit code: {result[0]['exit_code']}")

    # Test 5: Custom working directory
    print("\n[5] Custom working directory")
    print("-" * 80)
    db.execute("INSERT INTO shell_commands (command, working_directory) VALUES ('pwd', '/tmp')")
    result = db.execute("""
        SELECT stdout, working_directory
        FROM shell_commands
        WHERE command = 'pwd'
    """)
    print(f"Working dir: {result[0]['working_directory']}")
    print(f"Output: {result[0]['stdout'].strip()}")

    # Test 6: Timeout
    print("\n[6] Command with timeout")
    print("-" * 80)
    db.execute("INSERT INTO shell_commands (command, timeout_ms) VALUES ('sleep 10', 1000)")
    result = db.execute("""
        SELECT command, stderr, exit_code, execution_time_ms
        FROM shell_commands
        WHERE command = 'sleep 10'
    """)
    print(f"Exit code: {result[0]['exit_code']}")
    print(f"Error: {result[0]['stderr']}")
    print(f"Execution time: {result[0]['execution_time_ms']}ms")

    # Test 7: View all executed commands
    print("\n[7] All executed commands")
    print("-" * 80)
    result = db.execute("""
        SELECT command, exit_code, execution_time_ms
        FROM shell_commands
        ORDER BY execution_time_ms DESC
    """)
    for row in result:
        print(f"  {row['command'][:50]:50s} | exit={row['exit_code']:3d} | time={row['execution_time_ms']:4d}ms")

    print("\n" + "=" * 80)
    print("✅ Shell Commands Tests Complete!")
    print("=" * 80)


if __name__ == "__main__":
    test_shell_commands()
