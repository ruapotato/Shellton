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
    def __init__(self, model_path):
        """Initialize Shellton with fine-tuned model"""
        print("Loading Shellton...")
        print(f"Model: {model_path}")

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
                    results = self.db.execute(sql)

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

    args = parser.parse_args()

    # Create and run CLI
    cli = ShelltonCLI(args.model)
    cli.run()


if __name__ == "__main__":
    main()
