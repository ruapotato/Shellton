"""
Synthetic dataset generator for natural language to SQL training.
Generates thousands of NL→SQL pairs for system administration queries.
"""
import random
import json
from typing import List, Tuple


class SystemQueryGenerator:
    """Generate synthetic training data for NL→SQL model"""

    def __init__(self):
        # Process-related templates
        self.process_actions = [
            "show", "list", "find", "get", "display", "see", "view",
            "what are", "which", "tell me"
        ]

        self.kill_actions = [
            "kill", "stop", "terminate", "end", "close"
        ]

        self.process_filters = [
            ("using more than {size} memory", "memory_bytes > {bytes}"),
            ("using over {size} RAM", "memory_bytes > {bytes}"),
            ("with memory above {size}", "memory_bytes > {bytes}"),
            ("with CPU above {percent}%", "cpu_percent > {percent}"),
            ("using more than {percent}% CPU", "cpu_percent > {percent}"),
            ("named {name}", "name = '{name}'"),
            ("called {name}", "name = '{name}'"),
            ("owned by {user}", "username = '{user}'"),
            ("belonging to {user}", "username = '{user}'"),
            ("run by {user}", "username = '{user}'"),
            ("in {status} state", "status = '{status}'"),
            ("that are {status}", "status = '{status}'"),
        ]

        # File-related templates
        self.file_actions = [
            "find", "search for", "locate", "list", "show", "get", "display"
        ]

        self.file_filters = [
            ("larger than {size}", "size > {bytes}"),
            ("bigger than {size}", "size > {bytes}"),
            ("over {size}", "size > {bytes}"),
            ("modified in the last {time}", "modified_time > now() - {seconds}"),
            ("changed in the last {time}", "modified_time > now() - {seconds}"),
            ("edited recently", "modified_time > now() - 86400"),
            ("with extension {ext}", "extension = '{ext}'"),
            ("that are {ext} files", "extension = '{ext}'"),
            ("in directory {path}", "path LIKE '{path}%'"),
            ("under {path}", "path LIKE '{path}%'"),
            ("inside {path}", "path LIKE '{path}%'"),
        ]

        # Aggregation patterns
        self.aggregations = [
            ("how many", "COUNT(*)"),
            ("count", "COUNT(*)"),
            ("number of", "COUNT(*)"),
            ("total", "SUM({column})"),
            ("sum of", "SUM({column})"),
            ("average", "AVG({column})"),
            ("mean", "AVG({column})"),
            ("maximum", "MAX({column})"),
            ("max", "MAX({column})"),
            ("minimum", "MIN({column})"),
            ("min", "MIN({column})"),
        ]

    def generate_process_queries(self, n=3000) -> List[Tuple[str, str]]:
        """Generate process-related NL→SQL pairs"""
        examples = []

        # Simple listing
        simple_patterns = [
            ("show all processes", "SELECT * FROM processes"),
            ("list processes", "SELECT * FROM processes"),
            ("what processes are running", "SELECT * FROM processes"),
            ("show running processes", "SELECT * FROM processes"),
            ("display all processes", "SELECT * FROM processes"),
            ("get process list", "SELECT * FROM processes"),
            ("view processes", "SELECT * FROM processes"),
        ]
        examples.extend(simple_patterns)

        # Memory-based filters
        memory_sizes = [
            ("100MB", 104857600),
            ("500MB", 524288000),
            ("1GB", 1073741824),
            ("2GB", 2147483648),
        ]

        for action in self.process_actions[:7]:
            for nl_template, sql_template in self.process_filters[:3]:
                for size_name, size_bytes in memory_sizes:
                    if "{size}" in nl_template:
                        nl = f"{action} processes {nl_template.format(size=size_name)}"
                        sql = f"SELECT * FROM processes WHERE {sql_template.format(bytes=size_bytes)}"
                        examples.append((nl, sql))

        # CPU-based filters
        cpu_thresholds = [10, 25, 50, 75, 90]

        for action in self.process_actions[:7]:
            for nl_template, sql_template in [f for f in self.process_filters if "{percent}" in f[0]]:
                for pct in cpu_thresholds:
                    nl = f"{action} processes {nl_template.format(percent=pct)}"
                    sql = f"SELECT * FROM processes WHERE {sql_template.format(percent=pct)}"
                    examples.append((nl, sql))

        # Name-based filters
        process_names = ["chrome", "firefox", "python", "code", "java", "node", "docker", "postgres"]

        for action in self.process_actions[:7]:
            for name in process_names:
                examples.extend([
                    (f"{action} {name} processes", f"SELECT * FROM processes WHERE name = '{name}'"),
                    (f"{action} {name}", f"SELECT * FROM processes WHERE name = '{name}'"),
                    (f"{action} all {name} processes", f"SELECT * FROM processes WHERE name = '{name}'"),
                ])

        # User-based filters
        users = ["root", "www-data", "postgres", "mysql"]

        for action in self.process_actions[:5]:
            for nl_template, sql_template in [f for f in self.process_filters if "{user}" in f[0]]:
                for user in users:
                    nl = f"{action} processes {nl_template.format(user=user)}"
                    sql = f"SELECT * FROM processes WHERE {sql_template.format(user=user)}"
                    examples.append((nl, sql))

        # Status-based filters
        statuses = ["running", "sleeping", "zombie", "stopped"]

        for action in self.process_actions[:5]:
            for status in statuses:
                examples.extend([
                    (f"{action} {status} processes", f"SELECT * FROM processes WHERE status = '{status}'"),
                    (f"{action} processes that are {status}", f"SELECT * FROM processes WHERE status = '{status}'"),
                ])

        # Killing processes
        for name in process_names:
            examples.extend([
                (f"kill {name}", f"DELETE FROM processes WHERE name = '{name}'"),
                (f"stop {name}", f"DELETE FROM processes WHERE name = '{name}'"),
                (f"terminate {name}", f"DELETE FROM processes WHERE name = '{name}'"),
                (f"kill all {name} processes", f"DELETE FROM processes WHERE name LIKE '%{name}%'"),
                (f"stop all {name} processes", f"DELETE FROM processes WHERE name LIKE '%{name}%'"),
            ])

        # Kill by PID
        examples.extend([
            ("kill process 1234", "DELETE FROM processes WHERE pid = 1234"),
            ("terminate pid 5678", "DELETE FROM processes WHERE pid = 5678"),
            ("stop process with pid 999", "DELETE FROM processes WHERE pid = 999"),
        ])

        # Aggregations
        for agg_nl, agg_sql in self.aggregations[:3]:
            examples.extend([
                (f"{agg_nl} processes are running", f"SELECT {agg_sql} as count FROM processes"),
                (f"{agg_nl} processes", f"SELECT {agg_sql} as count FROM processes"),
            ])

        # Memory aggregations
        examples.extend([
            ("total memory used by processes", "SELECT SUM(memory_bytes) as total FROM processes"),
            ("how much memory are all processes using", "SELECT SUM(memory_bytes) as total FROM processes"),
            ("average memory per process", "SELECT AVG(memory_bytes) as avg FROM processes"),
        ])

        # Sorting and limits
        examples.extend([
            ("show top 10 memory users", "SELECT * FROM processes ORDER BY memory_bytes DESC LIMIT 10"),
            ("top memory consumers", "SELECT * FROM processes ORDER BY memory_bytes DESC LIMIT 10"),
            ("biggest memory hogs", "SELECT * FROM processes ORDER BY memory_bytes DESC LIMIT 10"),
            ("what's using the most memory", "SELECT * FROM processes ORDER BY memory_bytes DESC LIMIT 10"),
            ("show memory hogs", "SELECT * FROM memory_hogs"),
            ("memory hogs", "SELECT * FROM memory_hogs"),
            ("what's using the most CPU", "SELECT * FROM processes ORDER BY cpu_percent DESC LIMIT 5"),
            ("top CPU users", "SELECT * FROM processes ORDER BY cpu_percent DESC LIMIT 10"),
            ("CPU hogs", "SELECT * FROM cpu_hogs"),
            ("show cpu hogs", "SELECT * FROM cpu_hogs"),
            ("processes sorted by memory", "SELECT * FROM processes ORDER BY memory_bytes DESC"),
            ("processes sorted by CPU", "SELECT * FROM processes ORDER BY cpu_percent DESC"),
        ])

        # Complex queries
        examples.extend([
            ("show process names and memory", "SELECT name, memory_bytes FROM processes"),
            ("list process IDs and names", "SELECT pid, name FROM processes"),
            ("get process CPU and memory", "SELECT pid, name, cpu_percent, memory_bytes FROM processes"),
        ])

        return examples[:n]

    def generate_file_queries(self, n=2000) -> List[Tuple[str, str]]:
        """Generate file-related NL→SQL pairs"""
        examples = []

        # Basic patterns
        paths = ["/home", "/tmp", "/var/log", "/etc"]

        for action in self.file_actions:
            for path in paths:
                examples.extend([
                    (f"{action} files in {path}", f"SELECT * FROM files WHERE path LIKE '{path}/%'"),
                    (f"{action} files under {path}", f"SELECT * FROM files WHERE path LIKE '{path}/%'"),
                ])

        # Size-based filters
        file_sizes = [
            ("1MB", 1048576),
            ("10MB", 10485760),
            ("100MB", 104857600),
            ("1GB", 1073741824),
        ]

        for action in self.file_actions:
            for nl_template, sql_template in [f for f in self.file_filters if "{size}" in f[0]]:
                for size_name, size_bytes in file_sizes:
                    nl = f"{action} files {nl_template.format(size=size_name)}"
                    sql = f"SELECT * FROM files WHERE {sql_template.format(bytes=size_bytes)}"
                    examples.append((nl, sql))

        # Extension-based filters
        extensions = [".txt", ".pdf", ".py", ".log", ".conf", ".json", ".xml", ".jpg", ".mp4"]

        for action in self.file_actions:
            for ext in extensions:
                ext_name = ext[1:]  # Remove dot
                examples.extend([
                    (f"{action} {ext} files", f"SELECT * FROM files WHERE extension = '{ext}'"),
                    (f"{action} all {ext_name} files", f"SELECT * FROM files WHERE extension = '{ext}'"),
                    (f"where are my {ext} files", f"SELECT * FROM files WHERE extension = '{ext}'"),
                ])

        # Time-based filters
        time_filters = [
            ("hour", 3600),
            ("day", 86400),
            ("week", 604800),
        ]

        for action in self.file_actions:
            for time_name, time_seconds in time_filters:
                examples.extend([
                    (f"{action} files modified in the last {time_name}",
                     f"SELECT * FROM files WHERE modified_time > now() - {time_seconds}"),
                    (f"{action} files changed in the last {time_name}",
                     f"SELECT * FROM files WHERE modified_time > now() - {time_seconds}"),
                ])

        # Common patterns
        examples.extend([
            ("find large files", "SELECT * FROM files WHERE size > 104857600 ORDER BY size DESC"),
            ("show biggest files", "SELECT * FROM files ORDER BY size DESC LIMIT 10"),
            ("largest files", "SELECT * FROM files ORDER BY size DESC LIMIT 10"),
            ("find recently modified files", "SELECT * FROM files ORDER BY modified_time DESC LIMIT 20"),
            ("recently changed files", "SELECT * FROM files ORDER BY modified_time DESC LIMIT 20"),
            ("newest files", "SELECT * FROM files ORDER BY modified_time DESC LIMIT 20"),
            ("what's taking up space in /home",
             "SELECT path, size FROM files WHERE path LIKE '/home/%' ORDER BY size DESC LIMIT 20"),
            ("space usage in /tmp",
             "SELECT path, size FROM files WHERE path LIKE '/tmp/%' ORDER BY size DESC LIMIT 20"),
        ])

        # Aggregations
        examples.extend([
            ("how many files in /home", "SELECT COUNT(*) as count FROM files WHERE path LIKE '/home/%'"),
            ("total size of files in /tmp", "SELECT SUM(size) as total FROM files WHERE path LIKE '/tmp/%'"),
            ("count log files", "SELECT COUNT(*) as count FROM files WHERE extension = '.log'"),
        ])

        return examples[:n]

    def generate_system_queries(self, n=500) -> List[Tuple[str, str]]:
        """Generate system info and network queries"""
        examples = []

        # Memory queries
        examples.extend([
            ("how much memory", "SELECT value FROM system WHERE metric = 'memory_total'"),
            ("total memory", "SELECT value FROM system WHERE metric = 'memory_total'"),
            ("available memory", "SELECT value FROM system WHERE metric = 'memory_available'"),
            ("free memory", "SELECT value FROM system WHERE metric = 'memory_free'"),
            ("memory usage", "SELECT value FROM system WHERE metric = 'memory_percent'"),
            ("how much RAM", "SELECT value FROM system WHERE metric = 'memory_total'"),
        ])

        # CPU queries
        examples.extend([
            ("CPU usage", "SELECT value FROM system WHERE metric = 'cpu_percent'"),
            ("cpu percent", "SELECT value FROM system WHERE metric = 'cpu_percent'"),
            ("how many CPUs", "SELECT value FROM system WHERE metric = 'cpu_count'"),
            ("cpu count", "SELECT value FROM system WHERE metric = 'cpu_count'"),
            ("cpu frequency", "SELECT value FROM system WHERE metric LIKE 'cpu_freq%'"),
        ])

        # Disk queries
        examples.extend([
            ("disk space", "SELECT * FROM disks"),
            ("show disks", "SELECT * FROM disks"),
            ("disk usage", "SELECT * FROM disks"),
            ("how much disk space", "SELECT SUM(total_bytes) as total FROM disks"),
            ("free disk space", "SELECT SUM(free_bytes) as free FROM disks"),
            ("show partitions", "SELECT * FROM disks"),
        ])

        # System info
        examples.extend([
            ("show system info", "SELECT * FROM system"),
            ("system information", "SELECT * FROM system"),
            ("uptime", "SELECT value FROM system WHERE metric = 'uptime'"),
            ("how long has the system been running", "SELECT value FROM system WHERE metric = 'uptime'"),
            ("system uptime", "SELECT value FROM system WHERE metric = 'uptime'"),
            ("what's the hostname", "SELECT value FROM system WHERE metric = 'hostname'"),
            ("hostname", "SELECT value FROM system WHERE metric = 'hostname'"),
            ("platform", "SELECT value FROM system WHERE metric = 'platform'"),
        ])

        # Network queries
        examples.extend([
            ("show network connections", "SELECT * FROM connections"),
            ("network connections", "SELECT * FROM connections"),
            ("active connections", "SELECT * FROM connections WHERE status = 'ESTABLISHED'"),
            ("established connections", "SELECT * FROM established_connections"),
            ("listening ports", "SELECT * FROM listening_ports"),
            ("what ports are listening", "SELECT * FROM listening_ports"),
            ("show listening ports", "SELECT * FROM listening_ports"),
            ("what's listening on port 80", "SELECT * FROM connections WHERE local_port = 80"),
            ("connections to port 443", "SELECT * FROM connections WHERE remote_port = 443"),
        ])

        # User queries
        examples.extend([
            ("who is logged in", "SELECT * FROM users"),
            ("logged in users", "SELECT * FROM users"),
            ("show users", "SELECT * FROM users"),
            ("current users", "SELECT * FROM users"),
        ])

        return examples[:n]

    def generate_all(self) -> List[Tuple[str, str]]:
        """Generate complete dataset"""
        print("Generating synthetic dataset...")

        dataset = []

        print("  - Generating process queries...")
        dataset.extend(self.generate_process_queries(3000))

        print("  - Generating file queries...")
        dataset.extend(self.generate_file_queries(2000))

        print("  - Generating system/network queries...")
        dataset.extend(self.generate_system_queries(500))

        print(f"Generated {len(dataset)} total examples")

        # Shuffle to mix different query types
        random.shuffle(dataset)

        return dataset

    def save_dataset(self, filename="data/system_queries.jsonl"):
        """Save as JSONL for training"""
        dataset = self.generate_all()

        with open(filename, 'w') as f:
            for nl, sql in dataset:
                entry = {
                    "input": nl,
                    "output": sql,
                    "source": "synthetic"
                }
                f.write(json.dumps(entry) + '\n')

        print(f"\nSaved {len(dataset)} examples → {filename}")
        return len(dataset)


if __name__ == "__main__":
    gen = SystemQueryGenerator()
    count = gen.save_dataset()

    print("\nDataset generation complete!")
    print(f"Total examples: {count}")
    print("\nSample queries:")

    # Show some samples
    with open("data/system_queries.jsonl") as f:
        lines = f.readlines()
        samples = random.sample(lines, 10)

        for line in samples:
            data = json.loads(line)
            print(f"\n  NL: {data['input']}")
            print(f"  SQL: {data['output']}")
