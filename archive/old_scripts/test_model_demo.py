"""
Demo inference script showing how to use a trained model.
This demonstrates the concept - would use actual trained model in production.
"""
import json


def format_prompt(nl_query: str) -> str:
    """Format natural language query as Qwen3 prompt"""
    return f"""You are a SQL expert. Convert the following natural language query to SQL.

Natural Language: {nl_query}

SQL:"""


def generate_sql_demo(nl_query: str) -> str:
    """
    Demo SQL generation using pattern matching.
    In production, this would use the fine-tuned Qwen3-0.6B model.
    """
    # Simple pattern matching for demonstration
    patterns = {
        'memory': {
            'table': 'processes',
            'column': 'memory_bytes',
            'conditions': {
                '1GB': 1073741824,
                '500MB': 524288000,
                '100MB': 104857600
            }
        },
        'CPU': {
            'table': 'processes',
            'column': 'cpu_percent',
        },
        'file': {
            'table': 'files',
            'size_column': 'size',
        }
    }

    nl_lower = nl_query.lower()

    # Process queries
    if 'process' in nl_lower:
        if 'memory' in nl_lower or 'ram' in nl_lower:
            if '1gb' in nl_lower:
                return "SELECT * FROM processes WHERE memory_bytes > 1073741824"
            elif '500mb' in nl_lower:
                return "SELECT * FROM processes WHERE memory_bytes > 524288000"
            elif '100mb' in nl_lower:
                return "SELECT * FROM processes WHERE memory_bytes > 104857600"

        if 'cpu' in nl_lower:
            if '50' in nl_lower:
                return "SELECT * FROM processes WHERE cpu_percent > 50"
            elif '75' in nl_lower:
                return "SELECT * FROM processes WHERE cpu_percent > 75"

        if 'top' in nl_lower and 'memory' in nl_lower:
            return "SELECT * FROM processes ORDER BY memory_bytes DESC LIMIT 10"

        if 'top' in nl_lower and 'cpu' in nl_lower:
            return "SELECT * FROM processes ORDER BY cpu_percent DESC LIMIT 10"

        if 'kill' in nl_lower:
            # Extract process name
            for word in ['chrome', 'firefox', 'python', 'java']:
                if word in nl_lower:
                    return f"DELETE FROM processes WHERE name = '{word}'"

    if 'file' in nl_lower:
        if '100mb' in nl_lower or '100 mb' in nl_lower:
            return "SELECT * FROM files WHERE size > 104857600"
        elif '1gb' in nl_lower:
            return "SELECT * FROM files WHERE size > 1073741824"

        if '.py' in nl_lower or 'python' in nl_lower:
            return "SELECT * FROM files WHERE extension = '.py'"

    if 'disk' in nl_lower or 'partition' in nl_lower:
        return "SELECT * FROM disks"

    if 'listening' in nl_lower and 'port' in nl_lower:
        return "SELECT * FROM listening_ports"

    return "SELECT * FROM processes LIMIT 10"


def test_queries():
    """Test with sample queries"""
    test_cases = [
        "show processes using more than 1GB memory",
        "find files larger than 100MB",
        "what's using the most CPU",
        "top 10 memory users",
        "kill chrome",
        "show listening ports",
        "disk usage",
    ]

    print("=" * 80)
    print("DEMO: SQL Generation (Pattern-based, not ML)")
    print("=" * 80)
    print("\nIn production, this would use the fine-tuned Qwen3-0.6B model.")
    print("For now, showing pattern-based SQL generation:\n")

    for nl_query in test_cases:
        sql = generate_sql_demo(nl_query)
        print(f"📝 Input:  {nl_query}")
        print(f"🔹 SQL:    {sql}")
        print()


def interactive_demo():
    """Interactive demo mode"""
    print("\n" + "=" * 80)
    print("Interactive Demo Mode")
    print("=" * 80)
    print("Type natural language queries (or 'quit' to exit)")
    print("\nTry:")
    print("  - show processes using more than 1GB memory")
    print("  - find files larger than 100MB")
    print("  - top 10 memory users")
    print()

    while True:
        try:
            nl_query = input("nlsh-demo> ").strip()

            if not nl_query:
                continue

            if nl_query.lower() in ['quit', 'exit', 'q']:
                print("Goodbye!")
                break

            # Generate SQL
            sql = generate_sql_demo(nl_query)
            print(f"📊 Generated SQL: {sql}\n")

        except KeyboardInterrupt:
            print("\nGoodbye!")
            break
        except Exception as e:
            print(f"Error: {e}")


if __name__ == "__main__":
    import sys

    if len(sys.argv) > 1:
        # Command-line query
        nl_query = ' '.join(sys.argv[1:])
        sql = generate_sql_demo(nl_query)
        print(sql)
    elif '-i' in sys.argv or '--interactive' in sys.argv:
        # Interactive mode
        interactive_demo()
    else:
        # Run tests
        test_queries()

        print("\n💡 To try interactive mode: python test_model_demo.py -i")
        print("💡 Or single query: python test_model_demo.py 'show top memory users'")
