
# Project: Natural Language Shell via SQL Virtual Database

## Project Overview

We're building a natural language shell that translates English commands into SQL queries executed against a virtual database. The virtual database tables (processes, files, network, etc.) are backed by actual system operations, making SQL the interface layer for system administration.

**Architecture:**

```
User Input (English) → Fine-tuned Small LM → SQL Query → Virtual SQLite Tables → System Operations
```

**Example:**

```
"show me processes using more than 100MB" 
→ SELECT * FROM processes WHERE memory_bytes > 104857600
→ Queries virtual process table backed by psutil
→ Returns actual running processes
```

## Phase 1: Build the Virtual SQL Environment (START HERE)

### Core Technology Stack

-   **SQLite with APSW** (Another Python SQLite Wrapper) for virtual table support
-   **psutil** for process/system operations
-   **pathlib/os** for filesystem operations
-   **Python 3.10+**

### Virtual Tables to Implement

#### 1. Processes Table (CRITICAL - Start Here)

sql

```sql
CREATE VIRTUAL TABLE processes (
    pid INTEGER PRIMARY KEY,
    name TEXT,
    exe TEXT,              -- executable path
    cmdline TEXT,          -- full command line
    username TEXT,
    status TEXT,           -- running, sleeping, zombie, etc.
    cpu_percent REAL,
    memory_bytes INTEGER,
    memory_percent REAL,
    num_threads INTEGER,
    create_time REAL,      -- unix timestamp
    parent_pid INTEGER
);
```

**Operations:**

-   SELECT: List processes with filters
-   DELETE: Kill process by pid (sends SIGKILL)
-   UPDATE: Change process priority (nice level)

**Implementation requirements:**

-   Use `psutil.process_iter()` for SELECT
-   Handle NoSuchProcess and AccessDenied exceptions gracefully
-   For DELETE, use `psutil.Process(pid).kill()`
-   For UPDATE, use `psutil.Process(pid).nice(value)`

#### 2. Files Table

sql

```sql
CREATE VIRTUAL TABLE files (
    path TEXT PRIMARY KEY,
    name TEXT,
    parent_directory TEXT,
    size INTEGER,
    is_directory BOOLEAN,
    is_file BOOLEAN,
    is_symlink BOOLEAN,
    permissions TEXT,      -- octal like '0755'
    owner TEXT,
    group_name TEXT,
    modified_time REAL,    -- unix timestamp
    access_time REAL,
    created_time REAL,
    extension TEXT
);
```

**Operations:**

-   SELECT: Search/list files (implement recursive search via WHERE path LIKE pattern)
-   DELETE: Remove files/directories
-   INSERT: Create files/directories
-   UPDATE: Change permissions, owner

**Implementation notes:**

-   Start with limited directory scope (e.g., /home, /tmp) for performance
-   Use os.scandir() for efficient directory traversal
-   Implement lazy loading - only scan when WHERE clause specifies path
-   For DELETE on directories, use shutil.rmtree()

#### 3. Network Connections Table

sql

```sql
CREATE VIRTUAL TABLE connections (
    fd INTEGER,
    family TEXT,           -- AF_INET, AF_INET6
    type TEXT,             -- SOCK_STREAM, SOCK_DGRAM
    local_addr TEXT,
    local_port INTEGER,
    remote_addr TEXT,
    remote_port INTEGER,
    status TEXT,           -- ESTABLISHED, LISTEN, etc.
    pid INTEGER
);
```

**Operations:**

-   SELECT only (read-only view)
-   Use `psutil.net_connections(kind='inet')`

#### 4. System Info Table

sql

```sql
CREATE VIRTUAL TABLE system (
    metric TEXT PRIMARY KEY,
    value TEXT,
    unit TEXT
);
```

**Metrics to expose:**

-   cpu_count, cpu_percent, cpu_freq
-   memory_total, memory_available, memory_percent, memory_used
-   swap_total, swap_used, swap_percent
-   disk_total, disk_used, disk_free, disk_percent (per partition)
-   boot_time, uptime
-   platform, hostname, python_version

**Implementation:**

-   Compute on-demand via psutil functions
-   Cache with 1-second TTL to avoid excessive calls

#### 5. Disk Partitions Table

sql

```sql
CREATE VIRTUAL TABLE disks (
    device TEXT,
    mountpoint TEXT PRIMARY KEY,
    fstype TEXT,
    total_bytes INTEGER,
    used_bytes INTEGER,
    free_bytes INTEGER,
    percent_used REAL
);
```

**Operations:**

-   SELECT only
-   Use `psutil.disk_partitions()` and `psutil.disk_usage()`

#### 6. Users Table

sql

```sql
CREATE VIRTUAL TABLE users (
    username TEXT PRIMARY KEY,
    terminal TEXT,
    host TEXT,
    started_time REAL,
    pid INTEGER
);
```

**Operations:**

-   SELECT only
-   Use `psutil.users()`

### Virtual Table Implementation Pattern

**Use APSW's virtual table protocol:**

python

```python
import apsw
import psutil
from typing import List, Any

class ProcessVTable:
    def Create(self, db, modulename, dbname, tablename, *args):
        schema = """
        CREATE TABLE processes (
            pid INTEGER PRIMARY KEY,
            name TEXT,
            cpu_percent REAL,
            memory_bytes INTEGER,
            status TEXT,
            username TEXT
        )
        """
        return schema, ProcessTable()

class ProcessTable:
    def BestIndex(self, constraints, orderbys):
        """Query planner - which columns have constraints"""
        # Return cost estimate and index info
        # Lower cost = better index
        return None  # Simple implementation
    
    def Open(self):
        """Open cursor for iteration"""
        return ProcessCursor()
    
    def UpdateChangeRow(self, rowid, newvalues):
        """Handle UPDATE - change process nice level"""
        pid = rowid
        nice_value = newvalues[0]  # Assuming first column is nice
        proc = psutil.Process(pid)
        proc.nice(nice_value)
    
    def UpdateDeleteRow(self, rowid):
        """Handle DELETE - kill process"""
        pid = rowid
        proc = psutil.Process(pid)
        proc.kill()

class ProcessCursor:
    def __init__(self):
        self.processes = []
        self.index = 0
    
    def Filter(self, indexnum, indexname, constraintargs):
        """Start iteration with constraints"""
        # Fetch all processes
        self.processes = list(psutil.process_iter([
            'pid', 'name', 'cpu_percent', 'memory_info', 
            'status', 'username'
        ]))
        self.index = 0
    
    def Eof(self):
        """End of data?"""
        return self.index >= len(self.processes)
    
    def Rowid(self):
        """Return current rowid (pid)"""
        return self.processes[self.index].info['pid']
    
    def Column(self, col):
        """Return column value for current row"""
        proc = self.processes[self.index]
        if col == 0:  # pid
            return proc.info['pid']
        elif col == 1:  # name
            return proc.info['name']
        elif col == 2:  # cpu_percent
            return proc.info['cpu_percent']
        elif col == 3:  # memory_bytes
            return proc.info['memory_info'].rss if proc.info['memory_info'] else 0
        elif col == 4:  # status
            return proc.info['status']
        elif col == 5:  # username
            return proc.info['username']
    
    def Next(self):
        """Move to next row"""
        self.index += 1

# Register the module
connection = apsw.Connection(":memory:")
connection.createmodule("process_module", ProcessVTable())
connection.execute("CREATE VIRTUAL TABLE processes USING process_module")
```

### Database Setup Class

python

```python
# system_db.py
import apsw
import psutil
import os
from pathlib import Path

class SystemDatabase:
    def __init__(self):
        self.conn = apsw.Connection(":memory:")
        self._register_all_tables()
    
    def _register_all_tables(self):
        """Register all virtual table modules"""
        # Processes
        self.conn.createmodule("process_module", ProcessVTable())
        self.conn.execute("CREATE VIRTUAL TABLE processes USING process_module")
        
        # Files
        self.conn.createmodule("file_module", FileVTable())
        self.conn.execute("CREATE VIRTUAL TABLE files USING file_module")
        
        # Network
        self.conn.createmodule("network_module", NetworkVTable())
        self.conn.execute("CREATE VIRTUAL TABLE connections USING network_module")
        
        # System info
        self.conn.createmodule("system_module", SystemVTable())
        self.conn.execute("CREATE VIRTUAL TABLE system USING system_module")
        
        # Disks
        self.conn.createmodule("disk_module", DiskVTable())
        self.conn.execute("CREATE VIRTUAL TABLE disks USING disk_module")
        
        # Users
        self.conn.createmodule("user_module", UserVTable())
        self.conn.execute("CREATE VIRTUAL TABLE users USING user_module")
        
        # Create useful views
        self._create_views()
    
    def _create_views(self):
        """Create helpful SQL views"""
        self.conn.execute("""
            CREATE VIEW memory_hogs AS
            SELECT pid, name, memory_bytes, memory_percent
            FROM processes
            ORDER BY memory_bytes DESC
            LIMIT 10
        """)
        
        self.conn.execute("""
            CREATE VIEW cpu_hogs AS
            SELECT pid, name, cpu_percent
            FROM processes
            WHERE cpu_percent > 0
            ORDER BY cpu_percent DESC
            LIMIT 10
        """)
        
        self.conn.execute("""
            CREATE VIEW listening_ports AS
            SELECT local_port, pid, status
            FROM connections
            WHERE status = 'LISTEN'
        """)
    
    def execute(self, sql: str):
        """Execute SQL and return results"""
        try:
            cursor = self.conn.execute(sql)
            # Get column names
            if cursor.getdescription():
                columns = [desc[0] for desc in cursor.getdescription()]
                rows = cursor.fetchall()
                # Return as list of dicts
                return [dict(zip(columns, row)) for row in rows]
            else:
                # No results (INSERT, UPDATE, DELETE)
                return {"affected_rows": self.conn.changes()}
        except Exception as e:
            return {"error": str(e), "sql": sql}
    
    def test_queries(self):
        """Test that all tables work"""
        tests = [
            "SELECT COUNT(*) as count FROM processes",
            "SELECT * FROM processes LIMIT 5",
            "SELECT * FROM system WHERE metric LIKE 'cpu%'",
            "SELECT * FROM disks",
            "SELECT * FROM connections LIMIT 5",
            "SELECT * FROM memory_hogs",
        ]
        
        for sql in tests:
            print(f"\n{sql}")
            result = self.execute(sql)
            print(result)

if __name__ == "__main__":
    db = SystemDatabase()
    db.test_queries()
```

### Additional Features to Implement

#### Custom SQL Functions

python

```python
# Register custom functions for common operations
def register_custom_functions(conn):
    # Human-readable byte sizes
    def format_bytes(bytes_val):
        for unit in ['B', 'KB', 'MB', 'GB', 'TB']:
            if bytes_val < 1024.0:
                return f"{bytes_val:.2f} {unit}"
            bytes_val /= 1024.0
    
    conn.createscalarfunction("format_bytes", format_bytes, 1)
    
    # Current timestamp
    import time
    conn.createscalarfunction("now", lambda: time.time(), 0)
    
    # Pattern matching for process names
    def proc_like(name, pattern):
        import re
        return bool(re.search(pattern, name, re.IGNORECASE))
    
    conn.createscalarfunction("proc_like", proc_like, 2)

# Usage:
# SELECT name, format_bytes(memory_bytes) FROM processes
# SELECT * FROM processes WHERE proc_like(name, 'chrom.*')
```

#### Process Management Functions

python

```python
# Add these as special table functions or triggers

def kill_process_by_name(process_name):
    """Kill all processes matching name"""
    killed = []
    for proc in psutil.process_iter(['pid', 'name']):
        if process_name.lower() in proc.info['name'].lower():
            try:
                proc.kill()
                killed.append(proc.info['pid'])
            except:
                pass
    return killed

# Expose via special syntax or stored procedure
```

### Testing Requirements

Create comprehensive tests for each table:

python

```python
# tests/test_system_db.py
import pytest
from system_db import SystemDatabase

def test_process_table():
    db = SystemDatabase()
    
    # Can query processes
    result = db.execute("SELECT * FROM processes LIMIT 1")
    assert len(result) > 0
    assert 'pid' in result[0]
    assert 'name' in result[0]
    
    # Can filter by memory
    result = db.execute("SELECT * FROM processes WHERE memory_bytes > 1000000")
    assert all(r['memory_bytes'] > 1000000 for r in result)

def test_file_table():
    db = SystemDatabase()
    
    # Can list files in /tmp
    result = db.execute("SELECT * FROM files WHERE path LIKE '/tmp/%' LIMIT 10")
    assert len(result) <= 10

def test_system_table():
    db = SystemDatabase()
    
    result = db.execute("SELECT * FROM system")
    metrics = {r['metric'] for r in result}
    assert 'cpu_count' in metrics
    assert 'memory_total' in metrics

def test_kill_process():
    # Create a dummy process
    import subprocess
    proc = subprocess.Popen(['sleep', '60'])
    pid = proc.pid
    
    # Kill via SQL
    db = SystemDatabase()
    db.execute(f"DELETE FROM processes WHERE pid = {pid}")
    
    # Verify it's dead
    import time
    time.sleep(0.5)
    assert not psutil.pid_exists(pid)
```

## Phase 2: Synthetic Dataset Generation (AFTER Phase 1 Complete)

Once the virtual database is working, generate training data:

### Two-Stage Approach

**Stage 1: General SQL Knowledge**

-   Fine-tune on existing text-to-SQL datasets (Spider, WikiSQL)
-   Model learns SQL syntax, query structure, joins, aggregations
-   ~80k examples available

**Stage 2: System-Specific Adaptation**

-   Fine-tune on synthetic system administration queries
-   Model learns domain-specific vocabulary and patterns
-   ~10-15k examples needed

### Synthetic Data Generation Strategy

python

```python
# data_generator.py
import random
from typing import List, Tuple

class SystemQueryGenerator:
    def __init__(self):
        # Define entity templates
        self.process_actions = [
            "show", "list", "find", "get", "display", "see",
            "kill", "stop", "terminate", "end"
        ]
        
        self.process_filters = [
            ("using more than {size} memory", "memory_bytes > {bytes}"),
            ("with CPU above {percent}%", "cpu_percent > {percent}"),
            ("named {name}", "name = '{name}'"),
            ("owned by {user}", "username = '{user}'"),
            ("in {status} state", "status = '{status}'"),
        ]
        
        self.file_actions = [
            "find", "search for", "locate", "list", "show"
        ]
        
        self.file_filters = [
            ("larger than {size}", "size > {bytes}"),
            ("modified in the last {time}", "modified_time > now() - {seconds}"),
            ("with extension {ext}", "extension = '{ext}'"),
            ("in directory {path}", "path LIKE '{path}%'"),
        ]
        
        self.aggregations = [
            ("how many", "COUNT(*)"),
            ("total", "SUM({column})"),
            ("average", "AVG({column})"),
            ("maximum", "MAX({column})"),
            ("minimum", "MIN({column})"),
        ]
    
    def generate_process_queries(self, n=1000) -> List[Tuple[str, str]]:
        """Generate process-related NL→SQL pairs"""
        examples = []
        
        # Simple listing
        for action in self.process_actions[:6]:  # Only show/list actions
            examples.append((
                f"{action} processes",
                "SELECT * FROM processes"
            ))
            examples.append((
                f"{action} all processes",
                "SELECT * FROM processes"
            ))
        
        # With single filter
        for action in self.process_actions[:6]:
            for nl_filter, sql_filter in self.process_filters:
                # Fill in template values
                if "{size}" in nl_filter:
                    for size, bytes_val in [("100MB", 104857600), ("1GB", 1073741824)]:
                        nl = f"{action} processes {nl_filter.format(size=size)}"
                        sql = f"SELECT * FROM processes WHERE {sql_filter.format(bytes=bytes_val)}"
                        examples.append((nl, sql))
                
                elif "{percent}" in nl_filter:
                    for pct in [10, 25, 50, 75]:
                        nl = f"{action} processes {nl_filter.format(percent=pct)}"
                        sql = f"SELECT * FROM processes WHERE {sql_filter.format(percent=pct)}"
                        examples.append((nl, sql))
                
                elif "{name}" in nl_filter:
                    for name in ["chrome", "firefox", "python", "code"]:
                        nl = f"{action} processes {nl_filter.format(name=name)}"
                        sql = f"SELECT * FROM processes WHERE {sql_filter.format(name=name)}"
                        examples.append((nl, sql))
        
        # Killing processes
        for nl_filter, sql_filter in self.process_filters:
            if "{name}" in nl_filter:
                for name in ["chrome", "firefox", "python"]:
                    nl = f"kill {name}"
                    sql = f"DELETE FROM processes WHERE name = '{name}'"
                    examples.append((nl, sql))
                    
                    nl = f"stop all {name} processes"
                    sql = f"DELETE FROM processes WHERE name LIKE '%{name}%'"
                    examples.append((nl, sql))
        
        # Aggregations
        for agg_nl, agg_sql in self.aggregations:
            examples.append((
                f"{agg_nl} processes are running",
                f"SELECT {agg_sql} FROM processes"
            ))
            
            examples.append((
                f"{agg_nl} memory is being used",
                f"SELECT {agg_sql.format(column='memory_bytes')} FROM processes"
            ))
        
        # Sorting
        examples.extend([
            ("show top memory users", 
             "SELECT * FROM processes ORDER BY memory_bytes DESC LIMIT 10"),
            ("what's using the most CPU",
             "SELECT * FROM processes ORDER BY cpu_percent DESC LIMIT 5"),
            ("processes sorted by memory",
             "SELECT * FROM processes ORDER BY memory_bytes DESC"),
        ])
        
        # Joins
        examples.extend([
            ("what processes have network connections",
             "SELECT DISTINCT p.* FROM processes p JOIN connections c ON p.pid = c.pid"),
            ("show processes listening on ports",
             "SELECT p.name, c.local_port FROM processes p JOIN connections c ON p.pid = c.pid WHERE c.status = 'LISTEN'"),
        ])
        
        return examples[:n]
    
    def generate_file_queries(self, n=1000) -> List[Tuple[str, str]]:
        """Generate file-related NL→SQL pairs"""
        examples = []
        
        # Basic file operations
        for action in self.file_actions:
            examples.append((
                f"{action} files in /home",
                "SELECT * FROM files WHERE path LIKE '/home/%'"
            ))
        
        # With filters
        for action in self.file_actions:
            for nl_filter, sql_filter in self.file_filters:
                if "{size}" in nl_filter:
                    for size, bytes_val in [("1MB", 1048576), ("100MB", 104857600), ("1GB", 1073741824)]:
                        nl = f"{action} files {nl_filter.format(size=size)}"
                        sql = f"SELECT * FROM files WHERE {sql_filter.format(bytes=bytes_val)}"
                        examples.append((nl, sql))
                
                elif "{ext}" in nl_filter:
                    for ext in [".txt", ".pdf", ".py", ".log", ".conf"]:
                        nl = f"{action} {ext} files"
                        sql = f"SELECT * FROM files WHERE extension = '{ext}'"
                        examples.append((nl, sql))
        
        # Common patterns
        examples.extend([
            ("find large files", 
             "SELECT * FROM files WHERE size > 104857600 ORDER BY size DESC"),
            ("show biggest files",
             "SELECT * FROM files ORDER BY size DESC LIMIT 10"),
            ("find recently modified files",
             "SELECT * FROM files ORDER BY modified_time DESC LIMIT 20"),
            ("what's taking up space in /home",
             "SELECT path, size FROM files WHERE path LIKE '/home/%' ORDER BY size DESC LIMIT 20"),
        ])
        
        return examples[:n]
    
    def generate_system_queries(self, n=500) -> List[Tuple[str, str]]:
        """Generate system info queries"""
        examples = [
            ("how much memory", "SELECT value FROM system WHERE metric = 'memory_total'"),
            ("CPU usage", "SELECT value FROM system WHERE metric = 'cpu_percent'"),
            ("show system info", "SELECT * FROM system"),
            ("how much disk space", "SELECT SUM(total_bytes) FROM disks"),
            ("disk usage", "SELECT * FROM disks"),
            ("show disk space", "SELECT mountpoint, format_bytes(free_bytes) as free FROM disks"),
            ("uptime", "SELECT value FROM system WHERE metric = 'uptime'"),
            ("how long has the system been running", "SELECT value FROM system WHERE metric = 'uptime'"),
        ]
        
        return examples[:n]
    
    def generate_all(self) -> List[Tuple[str, str]]:
        """Generate complete dataset"""
        dataset = []
        dataset.extend(self.generate_process_queries(3000))
        dataset.extend(self.generate_file_queries(2000))
        dataset.extend(self.generate_system_queries(500))
        
        # Add variations using GPT-4
        # (optional, can be done in separate step)
        
        return dataset
    
    def save_dataset(self, filename="system_queries.jsonl"):
        """Save as JSONL for training"""
        import json
        
        dataset = self.generate_all()
        
        with open(filename, 'w') as f:
            for nl, sql in dataset:
                entry = {
                    "input": nl,
                    "output": sql,
                    "source": "synthetic"
                }
                f.write(json.dumps(entry) + '\n')
        
        print(f"Generated {len(dataset)} examples → {filename}")

if __name__ == "__main__":
    gen = SystemQueryGenerator()
    gen.save_dataset()
```

### Enhancing with GPT-4 Variations

python

```python
# enhance_dataset.py
import json
import openai
from typing import List, Tuple

def generate_variations(nl: str, sql: str, n=3) -> List[Tuple[str, str]]:
    """Use GPT-4 to generate natural variations"""
    prompt = f"""
    Generate {n} natural language variations of this command that would produce the same SQL:
    
    Original: "{nl}"
    SQL: {sql}
    
    Generate variations with different phrasings, word orders, and synonyms.
    Return only the variations, one per line.
    """
    
    response = openai.ChatCompletion.create(
        model="gpt-4",
        messages=[{"role": "user", "content": prompt}],
        temperature=0.8
    )
    
    variations = response.choices[0].message.content.strip().split('\n')
    return [(v.strip(), sql) for v in variations if v.strip()]

def enhance_dataset(input_file="system_queries.jsonl", output_file="enhanced_queries.jsonl"):
    """Add GPT-4 generated variations to dataset"""
    with open(input_file) as f:
        base_examples = [json.loads(line) for line in f]
    
    enhanced = []
    for example in base_examples:
        # Add original
        enhanced.append(example)
        
        # Add variations (sample 20% of dataset to avoid costs)
        if random.random() < 0.2:
            variations = generate_variations(example['input'], example['output'])
            for var_nl, sql in variations:
                enhanced.append({
                    "input": var_nl,
                    "output": sql,
                    "source": "gpt4_variation"
                })
    
    with open(output_file, 'w') as f:
        for ex in enhanced:
            f.write(json.dumps(ex) + '\n')
    
    print(f"Enhanced dataset: {len(enhanced)} examples")
```

## Phase 3: Model Training (AFTER Phase 2)

### Stage 1: Pre-train on General SQL

python

```python
# train_stage1.py
from transformers import AutoModelForSeq2SeqLM, AutoTokenizer, Trainer, TrainingArguments
from datasets import load_dataset

# Use existing text-to-SQL dataset
spider_dataset = load_dataset("spider")

# Or use a pre-trained text-to-SQL model
model = AutoModelForSeq2SeqLM.from_pretrained("gaussalgo/T5-LM-Large-text2sql-spider")
tokenizer = AutoTokenizer.from_pretrained("gaussalgo/T5-LM-Large-text2sql-spider")

# This gives us a model that already knows SQL syntax
# Can skip this stage if using pre-trained model
```

### Stage 2: Fine-tune on System Queries

python

```python
# train_stage2.py
from transformers import (
    AutoModelForSeq2SeqLM, 
    AutoTokenizer, 
    Trainer, 
    TrainingArguments,
    DataCollatorForSeq2Seq
)
from datasets import load_dataset
import torch

# Load pre-trained SQL model or T5-small
model_name = "gaussalgo/T5-LM-Large-text2sql-spider"  # or "t5-small"
model = AutoModelForSeq2SeqLM.from_pretrained(model_name)
tokenizer = AutoTokenizer.from_pretrained(model_name)

# Load our synthetic dataset
dataset = load_dataset('json', data_files='enhanced_queries.jsonl')
dataset = dataset['train'].train_test_split(test_size=0.1)

# Preprocessing
def preprocess_function(examples):
    inputs = [f"translate English to SQL: {inp}" for inp in examples['input']]
    targets = examples['output']
    
    model_inputs = tokenizer(inputs, max_length=512, truncation=True, padding='max_length')
    labels = tokenizer(targets, max_length=256, truncation=True, padding='max_length')
    
    model_inputs['labels'] = labels['input_ids']
    return model_inputs

tokenized_dataset = dataset.map(preprocess_function, batched=True)

# Training arguments
training_args = TrainingArguments(
    output_dir="./nl-to-sql-system",
    evaluation_strategy="steps",
    eval_steps=500,
    learning_rate=3e-5,
    per_device_train_batch_size=8,
    per_device_eval_batch_size=8,
    num_train_epochs=5,
    weight_decay=0.01,
    save_steps=1000,
    save_total_limit=3,
    logging_steps=100,
    fp16=True,  # Use mixed precision on 3090
    dataloader_num_workers=4,
)

# Data collator
data_collator = DataCollatorForSeq2Seq(tokenizer, model=model)

# Trainer
trainer = Trainer(
    model=model,
    args=training_args,
    train_dataset=tokenized_dataset['train'],
    eval_dataset=tokenized_dataset['test'],
    data_collator=data_collator,
)

# Train
trainer.train()

# Save final model
model.save_pretrained("./nl-to-sql-system-final")
tokenizer.save_pretrained("./nl-to-sql-system-final")
```

### Alternative: Smaller Model (Faster Inference)

python

```python
# For even faster inference, use smaller model
model_name = "google/flan-t5-small"  # 80M parameters
# or "google/flan-t5-base"  # 250M parameters

# Training on 3090 with 24GB:
# - flan-t5-small: ~30 min for 5 epochs on 10k examples
# - flan-t5-base: ~2 hours for 5 epochs on 10k examples
# - t5-large: ~6 hours for 5 epochs on 10k examples
```

## Phase 4: Shell Interface (AFTER Phase 3)

python

```python
# shell.py
from transformers import AutoModelForSeq2SeqLM, AutoTokenizer
from system_db import SystemDatabase
import readline  # For arrow keys and history
import atexit
import os

class NLShell:
    def __init__(self, model_path="./nl-to-sql-system-final"):
        print("Loading model...")
        self.model = AutoModelForSeq2SeqLM.from_pretrained(model_path)
        self.tokenizer = AutoTokenizer.from_pretrained(model_path)
        
        print("Initializing system database...")
        self.db = SystemDatabase()
        
        # Setup readline history
        histfile = os.path.join(os.path.expanduser("~"), ".nlshell_history")
        try:
            readline.read_history_file(histfile)
            readline.set_history_length(1000)
        except FileNotFoundError:
            pass
        atexit.register(readline.write_history_file, histfile)
        
        print("Ready!\n")
    
    def generate_sql(self, natural_language: str) -> str:
        """Convert NL to SQL using fine-tuned model"""
        input_text = f"translate English to SQL: {natural_language}"
        inputs = self.tokenizer(input_text, return_tensors="pt", max_length=512, truncation=True)
        
        outputs = self.model.generate(
            **inputs,
            max_length=256,
            num_beams=4,
            early_stopping=True
        )
        
        sql = self.tokenizer.decode(outputs[0], skip_special_tokens=True)
        return sql
    
    def execute(self, natural_language: str):
        """Execute natural language command"""
        # Generate SQL
        sql = self.generate_sql(natural_language)
        print(f"SQL: {sql}\n")
        
        # Execute
        result = self.db.execute(sql)
        
        # Format and display
        if isinstance(result, dict) and 'error' in result:
            print(f"Error: {result['error']}")
            return
        
        if isinstance(result, dict) and 'affected_rows' in result:
            print(f"Affected {result['affected_rows']} rows")
            return
        
        if not result:
            print("No results")
            return
        
        # Pretty print table
        self.print_table(result)
    
    def print_table(self, results):
        """Pretty print results as table"""
        if not results:
```

Retry

D

Continue

Edit

python

```python
        if not results:
            return
        
        # Get column names and widths
        columns = list(results[0].keys())
        widths = {col: len(col) for col in columns}
        
        # Calculate max width for each column
        for row in results:
            for col in columns:
                val = str(row[col])
                widths[col] = max(widths[col], len(val))
        
        # Print header
        header = " | ".join(col.ljust(widths[col]) for col in columns)
        print(header)
        print("-" * len(header))
        
        # Print rows (limit to 50 for readability)
        display_rows = results[:50]
        for row in display_rows:
            print(" | ".join(str(row[col]).ljust(widths[col]) for col in columns))
        
        if len(results) > 50:
            print(f"\n... {len(results) - 50} more rows")
        
        print(f"\n{len(results)} total rows")
    
    def run(self):
        """Start interactive shell"""
        print("Natural Language Shell - Type 'exit' or 'quit' to exit\n")
        
        while True:
            try:
                # Get input
                command = input("nlsh> ").strip()
                
                if not command:
                    continue
                
                if command.lower() in ['exit', 'quit', 'q']:
                    print("Goodbye!")
                    break
                
                # Special commands
                if command.lower() == 'help':
                    self.show_help()
                    continue
                
                if command.lower().startswith('sql:'):
                    # Direct SQL execution
                    sql = command[4:].strip()
                    result = self.db.execute(sql)
                    self.print_table(result)
                    continue
                
                # Execute natural language command
                self.execute(command)
                print()
                
            except KeyboardInterrupt:
                print("\n(Use 'exit' to quit)")
                continue
            except Exception as e:
                print(f"Error: {e}")
                import traceback
                traceback.print_exc()
    
    def show_help(self):
        """Show help information"""
        help_text = """
Natural Language Shell Commands:

Examples:
  - show me all processes
  - kill chrome
  - find files larger than 100MB
  - what's using the most memory
  - show disk space
  - list network connections
  - find python files in /home
  
Special commands:
  sql: <query>  - Execute SQL directly
  help          - Show this help
  exit/quit     - Exit shell

Tables available:
  - processes: Running processes (pid, name, cpu_percent, memory_bytes, etc.)
  - files: Filesystem (path, name, size, modified_time, etc.)
  - connections: Network connections (local_addr, remote_addr, status, pid)
  - system: System metrics (cpu_count, memory_total, uptime, etc.)
  - disks: Disk partitions (mountpoint, total_bytes, used_bytes, etc.)
  - users: Logged in users (username, terminal, host)

Views:
  - memory_hogs: Top 10 memory-consuming processes
  - cpu_hogs: Top 10 CPU-consuming processes
  - listening_ports: All listening ports
"""
        print(help_text)

if __name__ == "__main__":
    shell = NLShell()
    shell.run()
```

## Phase 5: Advanced Features (OPTIONAL - After Core Works)

### 1. Query Explanation Mode

python

```python
def explain_query(self, natural_language: str):
    """Explain what the generated SQL does"""
    sql = self.generate_sql(natural_language)
    
    # Use GPT-4 to explain (or create your own explainer)
    explanation_prompt = f"""
    Explain this SQL query in simple terms:
    
    Natural language: {natural_language}
    SQL: {sql}
    
    What does this query do?
    """
    
    # Or create rule-based explainer
    explanation = self.explain_sql(sql)
    print(f"SQL: {sql}")
    print(f"Explanation: {explanation}\n")
```

### 2. Confirmation for Destructive Operations

python

```python
def execute(self, natural_language: str):
    sql = self.generate_sql(natural_language)
    
    # Check if destructive
    if any(keyword in sql.upper() for keyword in ['DELETE', 'DROP', 'TRUNCATE', 'UPDATE']):
        print(f"SQL: {sql}")
        confirm = input("This is a destructive operation. Continue? [y/N] ")
        if confirm.lower() != 'y':
            print("Cancelled")
            return
    else:
        print(f"SQL: {sql}\n")
    
    result = self.db.execute(sql)
    # ... rest of execution
```

### 3. Multi-turn Conversation with Context

python

```python
class NLShell:
    def __init__(self, model_path):
        # ... existing init ...
        self.conversation_history = []
        self.last_result = None
    
    def execute(self, natural_language: str):
        # Add context from previous queries
        if self.conversation_history:
            # Use last query for context
            context = f"Previous: {self.conversation_history[-1]}\nCurrent: {natural_language}"
            sql = self.generate_sql(context)
        else:
            sql = self.generate_sql(natural_language)
        
        # Store in history
        self.conversation_history.append(natural_language)
        if len(self.conversation_history) > 5:
            self.conversation_history.pop(0)
        
        # Execute and store result
        result = self.db.execute(sql)
        self.last_result = result
        
        # ... rest of execution
```

### 4. Alias/Macro System

python

```python
# config.json
{
    "aliases": {
        "hogs": "show me the top 10 memory users",
        "chrome": "show chrome processes",
        "clean": "find files in /tmp older than 7 days",
        "ports": "show listening ports"
    }
}

def execute(self, natural_language: str):
    # Check for aliases
    if natural_language in self.aliases:
        natural_language = self.aliases[natural_language]
        print(f"Alias expanded to: {natural_language}")
    
    # Continue with normal execution
    sql = self.generate_sql(natural_language)
    # ...
```

### 5. Export Results

python

```python
def execute(self, natural_language: str):
    # ... generate and execute SQL ...
    
    # Check if user wants to export
    if natural_language.lower().endswith('to csv') or natural_language.lower().endswith('to json'):
        format_type = 'csv' if 'csv' in natural_language.lower() else 'json'
        self.export_results(result, format_type)
    else:
        self.print_table(result)

def export_results(self, results, format_type='csv'):
    """Export results to file"""
    import csv
    import json
    from datetime import datetime
    
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    
    if format_type == 'csv':
        filename = f"results_{timestamp}.csv"
        with open(filename, 'w', newline='') as f:
            if results:
                writer = csv.DictWriter(f, fieldnames=results[0].keys())
                writer.writeheader()
                writer.writerows(results)
        print(f"Exported {len(results)} rows to {filename}")
    
    elif format_type == 'json':
        filename = f"results_{timestamp}.json"
        with open(filename, 'w') as f:
            json.dump(results, f, indent=2)
        print(f"Exported {len(results)} rows to {filename}")
```

### 6. Scheduled/Background Queries

python

```python
import threading
import time

class BackgroundMonitor:
    def __init__(self, shell):
        self.shell = shell
        self.monitors = []
        self.running = True
    
    def add_monitor(self, name, query, interval_seconds, action):
        """Add a monitoring query"""
        self.monitors.append({
            'name': name,
            'query': query,
            'interval': interval_seconds,
            'action': action,
            'last_run': 0
        })
    
    def run(self):
        """Background monitoring loop"""
        while self.running:
            current_time = time.time()
            
            for monitor in self.monitors:
                if current_time - monitor['last_run'] >= monitor['interval']:
                    # Execute query
                    result = self.shell.db.execute(
                        self.shell.generate_sql(monitor['query'])
                    )
                    
                    # Run action if results
                    if result:
                        monitor['action'](result)
                    
                    monitor['last_run'] = current_time
            
            time.sleep(1)

# Usage:
# monitor = BackgroundMonitor(shell)
# monitor.add_monitor(
#     "high_cpu_alert",
#     "show processes with CPU above 80%",
#     interval_seconds=10,
#     action=lambda result: print(f"ALERT: {len(result)} high CPU processes!")
# )
# threading.Thread(target=monitor.run, daemon=True).start()
```

## Testing & Validation

### Comprehensive Test Suite

python

```python
# tests/test_integration.py
import pytest
from shell import NLShell
import time

class TestNLShell:
    @pytest.fixture
    def shell(self):
        return NLShell(model_path="./nl-to-sql-system-final")
    
    def test_list_processes(self, shell):
        """Test basic process listing"""
        sql = shell.generate_sql("show me all processes")
        assert "SELECT" in sql.upper()
        assert "processes" in sql.lower()
        
        result = shell.db.execute(sql)
        assert len(result) > 0
        assert 'pid' in result[0]
    
    def test_filter_processes(self, shell):
        """Test filtering processes"""
        sql = shell.generate_sql("show processes using more than 100MB")
        result = shell.db.execute(sql)
        
        # Verify all results match filter
        for proc in result:
            assert proc['memory_bytes'] > 100 * 1024 * 1024
    
    def test_kill_process(self, shell):
        """Test process killing"""
        import subprocess
        
        # Spawn dummy process
        proc = subprocess.Popen(['sleep', '60'])
        pid = proc.pid
        time.sleep(0.5)
        
        # Kill via NL command
        sql = shell.generate_sql(f"kill process {pid}")
        shell.db.execute(sql)
        
        # Verify dead
        time.sleep(0.5)
        import psutil
        assert not psutil.pid_exists(pid)
    
    def test_file_search(self, shell):
        """Test file searching"""
        sql = shell.generate_sql("find files in /tmp")
        result = shell.db.execute(sql)
        
        for file in result:
            assert file['path'].startswith('/tmp')
    
    def test_system_info(self, shell):
        """Test system information queries"""
        sql = shell.generate_sql("show memory usage")
        result = shell.db.execute(sql)
        
        assert len(result) > 0
    
    def test_aggregation(self, shell):
        """Test aggregation queries"""
        sql = shell.generate_sql("how many processes are running")
        result = shell.db.execute(sql)
        
        assert len(result) == 1
        assert 'COUNT(*)' in str(result[0])
    
    def test_join_query(self, shell):
        """Test queries with joins"""
        sql = shell.generate_sql("show processes with network connections")
        assert "JOIN" in sql.upper()
        
        result = shell.db.execute(sql)
        # Should return processes that have connections
    
    def test_sorting(self, shell):
        """Test sorted queries"""
        sql = shell.generate_sql("show top 5 memory users")
        result = shell.db.execute(sql)
        
        assert len(result) <= 5
        # Verify descending order
        for i in range(len(result) - 1):
            assert result[i]['memory_bytes'] >= result[i+1]['memory_bytes']
```

### Model Performance Testing

python

```python
# tests/test_model_accuracy.py
import json
from shell import NLShell

def test_model_accuracy():
    """Test model accuracy on held-out test set"""
    shell = NLShell()
    
    # Load test set
    with open('test_queries.jsonl') as f:
        test_cases = [json.loads(line) for line in f]
    
    correct = 0
    total = len(test_cases)
    
    for case in test_cases:
        generated_sql = shell.generate_sql(case['input'])
        expected_sql = case['output']
        
        # Normalize SQL for comparison
        gen_norm = normalize_sql(generated_sql)
        exp_norm = normalize_sql(expected_sql)
        
        if gen_norm == exp_norm:
            correct += 1
        else:
            print(f"MISMATCH:")
            print(f"  Input: {case['input']}")
            print(f"  Expected: {expected_sql}")
            print(f"  Generated: {generated_sql}\n")
    
    accuracy = correct / total
    print(f"Accuracy: {accuracy:.2%} ({correct}/{total})")
    
    assert accuracy > 0.85, f"Model accuracy too low: {accuracy:.2%}"

def normalize_sql(sql):
    """Normalize SQL for comparison"""
    sql = sql.upper().strip()
    # Remove extra whitespace
    sql = ' '.join(sql.split())
    # Remove semicolons
    sql = sql.rstrip(';')
    return sql
```

## Deployment Package

### Requirements File

txt

```txt
# requirements.txt
apsw>=3.40.0.0
psutil>=5.9.0
transformers>=4.30.0
torch>=2.0.0
datasets>=2.14.0
peft>=0.4.0
accelerate>=0.20.0
sentencepiece>=0.1.99
protobuf>=3.20.0
tabulate>=0.9.0
```

### Installation Script

bash

```bash
#!/bin/bash
# install.sh

echo "Installing NL Shell..."

# Create virtual environment
python3 -m venv venv
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Download pre-trained model (if not training from scratch)
# python download_model.py

# Test installation
python -c "from shell import NLShell; print('Installation successful!')"

echo "Installation complete!"
echo "Run: source venv/bin/activate && python shell.py"
```

### Docker Container (Optional)

dockerfile

```dockerfile
# Dockerfile
FROM python:3.10-slim

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application
COPY . .

# Run shell
CMD ["python", "shell.py"]
```

## Project Structure

```
nl-shell/
├── README.md
├── requirements.txt
├── install.sh
├── Dockerfile
├── system_db.py          # Virtual database implementation
├── shell.py              # Interactive shell
├── data_generator.py     # Synthetic data generation
├── enhance_dataset.py    # GPT-4 data enhancement
├── train_stage1.py       # General SQL training
├── train_stage2.py       # System-specific fine-tuning
├── vtables/              # Virtual table implementations
│   ├── __init__.py
│   ├── process.py
│   ├── file.py
│   ├── network.py
│   ├── system.py
│   ├── disk.py
│   └── user.py
├── tests/
│   ├── test_system_db.py
│   ├── test_integration.py
│   └── test_model_accuracy.py
├── data/
│   ├── system_queries.jsonl
│   ├── enhanced_queries.jsonl
│   └── test_queries.jsonl
└── models/
    ├── nl-to-sql-system-final/
    └── checkpoints/
```

## Success Metrics

After implementation, verify:

1.  **Virtual Database Works:**
    -   All 6 tables queryable
    -   SELECT returns correct data
    -   DELETE/UPDATE triggers system actions
    -   No crashes on edge cases
2.  **Model Performance:**
    -   > 85% accuracy on test set
        
    -   <200ms inference time on CPU
    -   Handles variations in phrasing
    -   Generates valid SQL >95% of time
3.  **User Experience:**
    -   Shell is responsive
    -   Error messages are clear
    -   Results are readable
    -   No confusing behavior
4.  **Coverage:**
    -   Can list/filter/kill processes
    -   Can search/find/delete files
    -   Can query system information
    -   Can view network connections

## Next Steps for Claude Code

**Start with Phase 1 - Build the virtual SQL environment:**

1.  Install APSW: `pip install apsw psutil`
2.  Create `system_db.py` with SystemDatabase class
3.  Implement ProcessVTable first (most important)
4.  Test process queries work: SELECT, DELETE
5.  Implement FileVTable second
6.  Add remaining tables (network, system, disk, users)
7.  Create useful views (memory_hogs, cpu_hogs, etc.)
8.  Add custom SQL functions (format_bytes, etc.)
9.  Write comprehensive tests
10.  Verify all tables work correctly

**Only after Phase 1 is complete and tested, move to Phase 2 (synthetic data generation).**

The virtual database is the foundation - everything else builds on it. Make it rock solid first.
