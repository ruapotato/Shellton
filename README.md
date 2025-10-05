# Shellton

Natural language shell interface powered by SQL virtual tables and a fine-tuned LLM.

```bash
$ python3 shellton.py
shellton> show me disk space
→ SELECT stdout FROM shell_commands WHERE command = 'df -h'

Filesystem      Size  Used Avail Use% Mounted on
/dev/sda1        50G   32G   16G  67% /
```

## Quick Start

```bash
# Install dependencies
pip install -r requirements.txt

# Run interactive shell
python3 shellton.py

# Execute single query
python3 shellton.py -e "show me memory usage"

# Enable debug mode
python3 shellton.py --debug
```

## How It Works

1. **Natural language input** → Fine-tuned Qwen3-0.6B model
2. **SQL generation** → Model outputs SQL query
3. **Virtual table execution** → APSW virtual tables execute system operations
4. **Results** → Formatted output returned to user

## Virtual Tables

- `shell_commands` - Execute bash commands
- `file_operations` - Read/write files
- `environment` - Environment variables
- `text_processing` - grep/sed/awk operations
- `processes` - Process information
- `connections` - Network connections
- `disks` - Disk usage
- `users` - Logged in users

## Training

The model achieves **96.15% accuracy** (125/130 test examples) through:

1. **Stage 1**: Pre-training on 1000 SQL examples
2. **Stage 2**: Fine-tuning on Shellton-specific queries with hard negative mining

See [TRAINING_METHODOLOGY.md](TRAINING_METHODOLOGY.md) for details.

## Project Structure

```
shellton.py          # Main CLI interface
system_db.py         # Virtual table database
vtables/             # Virtual table implementations
├── shell.py         # Shell command execution
├── file_ops.py      # File operations
├── environment.py   # Environment variables
└── ...
```

## License

GPL-3.0 License - Copyright (c) 2024 David Hamner

## Contributing

Contributions welcome! Please open an issue or PR.
