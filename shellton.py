#!/usr/bin/env python3
"""
Shellton - Natural Language Shell via SQL Virtual Tables

Interactive CLI for executing natural language commands translated to SQL.
"""

import sys
import torch
from transformers import AutoTokenizer, AutoModelForCausalLM
from peft import PeftModel
import argparse
from system_db import SystemDatabase


class ShelltonCLI:
    def __init__(self, model_path, debug=False):
        """Initialize Shellton with fine-tuned model"""
        self.debug = debug

        print("Loading Shellton...")
        print(f"Model: {model_path}")
        if debug:
            print("DEBUG MODE: Enabled")

        # Load tokenizer
        print("Loading tokenizer...")
        self.tokenizer = AutoTokenizer.from_pretrained(
            model_path,
            trust_remote_code=True
        )

        # Load base model
        print("Loading base model...")
        self.model = AutoModelForCausalLM.from_pretrained(
            "Qwen/Qwen3-0.6B",
            torch_dtype=torch.float32,
            device_map="cpu",
            trust_remote_code=True
        )

        # Load LoRA adapter
        print("Loading LoRA adapter...")
        self.model = PeftModel.from_pretrained(
            self.model,
            model_path,
            torch_dtype=torch.float32
        )

        self.model.eval()

        # Initialize virtual database
        print("Initializing virtual database...")
        self.db = SystemDatabase()

        print("✓ Shellton ready!\n")

    def translate(self, nl_query):
        """Translate natural language to SQL"""
        # Format prompt
        prompt = (
            "<|im_start|>system\n"
            "You are a SQL expert. Convert natural language to SQL queries for the Shellton virtual table system."
            "<|im_end|>\n"
            "<|im_start|>user\n"
            f"{nl_query}"
            "<|im_end|>\n"
            "<|im_start|>assistant\n"
        )

        if self.debug:
            print(f"\n[DEBUG] Prompt:\n{prompt}\n")

        # Tokenize
        inputs = self.tokenizer(prompt, return_tensors="pt")

        # Generate
        with torch.no_grad():
            outputs = self.model.generate(
                **inputs,
                max_new_tokens=150,
                do_sample=False,
                pad_token_id=self.tokenizer.eos_token_id,
                eos_token_id=self.tokenizer.eos_token_id
            )

        # Decode
        response = self.tokenizer.decode(outputs[0], skip_special_tokens=False)

        if self.debug:
            print(f"[DEBUG] Raw response:\n{response}\n")

        # Extract SQL - everything between last "assistant" and end token
        if "<|im_start|>assistant" in response:
            # Get everything after the last assistant marker
            sql = response.split("<|im_start|>assistant")[-1]
            # Remove end tokens
            sql = sql.replace("<|im_end|>", "").replace("<|endoftext|>", "").strip()
        else:
            # Fallback: just clean the response
            sql = response.replace(prompt, "").strip()
            sql = sql.replace("<|im_end|>", "").replace("<|endoftext|>", "").strip()

        if self.debug:
            print(f"[DEBUG] Extracted SQL:\n{sql}\n")

        return sql

    def run(self):
        """Run interactive REPL"""
        print("=" * 70)
        print("Shellton - Natural Language Shell")
        print("=" * 70)
        print()
        print("Type your command in plain English, or:")
        print("  'help' - Show available virtual tables")
        print("  'exit' or 'quit' - Exit shell")
        print()

        while True:
            try:
                # Get input
                nl_query = input("shellton> ").strip()

                if not nl_query:
                    continue

                # Handle commands
                if nl_query.lower() in ['exit', 'quit']:
                    print("\nGoodbye!")
                    break

                if nl_query.lower() == 'help':
                    self.show_help()
                    continue

                # Translate to SQL
                print()
                sql = self.translate(nl_query)
                print(f"→ {sql}")
                print()

                # Execute SQL
                try:
                    if self.debug:
                        print(f"[DEBUG] Executing SQL: {sql}\n")

                    # Special handling for writable virtual tables
                    # These tables need INSERT first, but model generates SELECT
                    import re

                    if sql.strip().upper().startswith('SELECT'):
                        # Handle shell_commands
                        if 'shell_commands' in sql.lower() and 'where command' in sql.lower():
                            match = re.search(r"WHERE\s+command\s*=\s*['\"]([^'\"]+)['\"]", sql, re.IGNORECASE)
                            if match:
                                command = match.group(1)
                                insert_sql = f"INSERT INTO shell_commands (command) VALUES ('{command}')"
                                if self.debug:
                                    print(f"[DEBUG] Pre-executing: {insert_sql}\n")
                                self.db.execute(insert_sql)

                        # Handle file_operations
                        elif 'file_operations' in sql.lower() and 'where path' in sql.lower():
                            match = re.search(r"WHERE\s+path\s*=\s*['\"]([^'\"]+)['\"]", sql, re.IGNORECASE)
                            if match:
                                path = match.group(1)
                                insert_sql = f"INSERT INTO file_operations (path, operation) VALUES ('{path}', 'read')"
                                if self.debug:
                                    print(f"[DEBUG] Pre-executing: {insert_sql}\n")
                                self.db.execute(insert_sql)

                    results = self.db.execute(sql)

                    if self.debug:
                        print(f"[DEBUG] Results type: {type(results)}")
                        print(f"[DEBUG] Results: {results}\n")

                    if results:
                        for row in results:
                            # Pretty print row
                            if isinstance(row, dict):
                                for key, value in row.items():
                                    print(f"  {key}: {value}")
                            elif hasattr(row, '_asdict'):  # Named tuple
                                for key, value in row._asdict().items():
                                    print(f"  {key}: {value}")
                            else:
                                print(f"  {row}")
                        print()
                    else:
                        print("✓ Query executed successfully\n")

                except Exception as e:
                    print(f"✗ Execution error: {e}\n")
                    if self.debug:
                        import traceback
                        print(f"[DEBUG] Full traceback:")
                        traceback.print_exc()

            except KeyboardInterrupt:
                print("\n\nInterrupted. Type 'exit' to quit.")
                continue
            except EOFError:
                print("\n\nGoodbye!")
                break
            except Exception as e:
                print(f"\nError: {e}")
                print()

    def show_help(self):
        """Show available virtual tables"""
        print()
        print("=" * 70)
        print("Shellton Virtual Tables")
        print("=" * 70)
        print()
        print("1. shell_commands - Execute bash commands")
        print("   Example: 'show me free disk space'")
        print("   → SELECT stdout FROM shell_commands WHERE command = 'df -h'")
        print()
        print("2. file_operations - File system operations")
        print("   Example: 'read /etc/hosts'")
        print("   → SELECT content FROM file_operations WHERE path = '/etc/hosts'")
        print()
        print("3. environment - Environment variables")
        print("   Example: 'show PATH'")
        print("   → SELECT value FROM environment WHERE name = 'PATH'")
        print()
        print("4. text_processing - grep, sed, awk operations")
        print("   Example: 'search for errors in /var/log/syslog'")
        print("   → INSERT INTO text_processing (input, operation, pattern)")
        print("     VALUES ('/var/log/syslog', 'grep', 'error')")
        print()
        print("=" * 70)
        print()


def main():
    parser = argparse.ArgumentParser(
        description="Shellton - Natural Language Shell via SQL"
    )
    parser.add_argument(
        "--model",
        default="models/qwen3-sql-v2-negatives-round2",
        help="Path to fine-tuned model (default: models/qwen3-sql-v2-negatives-round2)"
    )
    parser.add_argument(
        "--debug",
        action="store_true",
        help="Enable debug mode to see prompts, responses, and execution details"
    )
    parser.add_argument(
        "-e", "--execute",
        type=str,
        help="Execute a single natural language query and exit"
    )

    args = parser.parse_args()

    # Create CLI
    cli = ShelltonCLI(args.model, debug=args.debug)

    # Single query mode
    if args.execute:
        sql = cli.translate(args.execute)
        print(f"→ {sql}")
        print()

        # Execute SQL
        try:
            if cli.debug:
                print(f"[DEBUG] Executing SQL: {sql}\n")

            # Special handling for writable virtual tables
            import re

            if sql.strip().upper().startswith('SELECT'):
                # Handle shell_commands
                if 'shell_commands' in sql.lower() and 'where command' in sql.lower():
                    match = re.search(r"WHERE\s+command\s*=\s*['\"]([^'\"]+)['\"]", sql, re.IGNORECASE)
                    if match:
                        command = match.group(1)
                        insert_sql = f"INSERT INTO shell_commands (command) VALUES ('{command}')"
                        if cli.debug:
                            print(f"[DEBUG] Pre-executing: {insert_sql}\n")
                        cli.db.execute(insert_sql)

                # Handle file_operations
                elif 'file_operations' in sql.lower() and 'where path' in sql.lower():
                    match = re.search(r"WHERE\s+path\s*=\s*['\"]([^'\"]+)['\"]", sql, re.IGNORECASE)
                    if match:
                        path = match.group(1)
                        insert_sql = f"INSERT INTO file_operations (path, operation) VALUES ('{path}', 'read')"
                        if cli.debug:
                            print(f"[DEBUG] Pre-executing: {insert_sql}\n")
                        cli.db.execute(insert_sql)

            results = cli.db.execute(sql)

            if cli.debug:
                print(f"[DEBUG] Results type: {type(results)}")
                print(f"[DEBUG] Results: {results}\n")

            if results:
                if isinstance(results, list):
                    for row in results:
                        if isinstance(row, dict):
                            for key, value in row.items():
                                print(f"  {key}: {value}")
                        elif hasattr(row, '_asdict'):
                            for key, value in row._asdict().items():
                                print(f"  {key}: {value}")
                        else:
                            print(f"  {row}")
                    print()
                elif isinstance(results, dict):
                    if 'error' in results:
                        print(f"✗ Error: {results['error']}\n")
                    else:
                        for key, value in results.items():
                            print(f"  {key}: {value}")
                        print()
            else:
                print("✓ Query executed successfully\n")

        except Exception as e:
            print(f"✗ Execution error: {e}\n")
            if cli.debug:
                import traceback
                traceback.print_exc()
    else:
        # Interactive mode
        cli.run()


if __name__ == "__main__":
    main()
