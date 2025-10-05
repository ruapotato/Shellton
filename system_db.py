"""
SystemDatabase - Main class integrating all virtual tables.
Provides SQL interface to system operations.
"""
import apsw
import time
from vtables.process import ProcessVTable
from vtables.file import FileVTable
from vtables.network import NetworkVTable
from vtables.system import SystemVTable
from vtables.disk import DiskVTable
from vtables.user import UserVTable
from vtables.shell import ShellCommandsWritableVTable
from vtables.file_ops import FileOperationsVTable
from vtables.environment import EnvironmentVTable
from vtables.text_proc import TextProcessingVTable


class SystemDatabase:
    """Virtual database for system operations"""

    def __init__(self):
        """Initialize the system database with all virtual tables"""
        self.conn = apsw.Connection(":memory:")
        self._register_all_tables()
        self._register_custom_functions()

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

        # Shell Commands (writable)
        self.conn.createmodule("shell_module", ShellCommandsWritableVTable())
        self.conn.execute("CREATE VIRTUAL TABLE shell_commands USING shell_module")

        # File Operations (writable)
        self.conn.createmodule("file_ops_module", FileOperationsVTable())
        self.conn.execute("CREATE VIRTUAL TABLE file_operations USING file_ops_module")

        # Environment Variables (writable)
        self.conn.createmodule("env_module", EnvironmentVTable())
        self.conn.execute("CREATE VIRTUAL TABLE environment USING env_module")

        # Text Processing (writable)
        self.conn.createmodule("text_module", TextProcessingVTable())
        self.conn.execute("CREATE VIRTUAL TABLE text_processing USING text_module")

        # Create useful views
        self._create_views()

    def _create_views(self):
        """Create helpful SQL views"""
        # Top 10 memory consumers
        self.conn.execute("""
            CREATE VIEW memory_hogs AS
            SELECT pid, name, memory_bytes, memory_percent
            FROM processes
            ORDER BY memory_bytes DESC
            LIMIT 10
        """)

        # Top 10 CPU consumers
        self.conn.execute("""
            CREATE VIEW cpu_hogs AS
            SELECT pid, name, cpu_percent
            FROM processes
            WHERE cpu_percent > 0
            ORDER BY cpu_percent DESC
            LIMIT 10
        """)

        # Listening ports
        self.conn.execute("""
            CREATE VIEW listening_ports AS
            SELECT local_port, pid, status, local_addr
            FROM connections
            WHERE status = 'LISTEN'
        """)

        # Established connections
        self.conn.execute("""
            CREATE VIEW established_connections AS
            SELECT local_addr, local_port, remote_addr, remote_port, pid
            FROM connections
            WHERE status = 'ESTABLISHED'
        """)

    def _register_custom_functions(self):
        """Register custom SQL functions"""

        # Human-readable byte sizes
        def format_bytes(bytes_val):
            if bytes_val is None:
                return "0 B"
            bytes_val = float(bytes_val)
            for unit in ['B', 'KB', 'MB', 'GB', 'TB']:
                if bytes_val < 1024.0:
                    return f"{bytes_val:.2f} {unit}"
                bytes_val /= 1024.0
            return f"{bytes_val:.2f} PB"

        self.conn.createscalarfunction("format_bytes", format_bytes, 1)

        # Current timestamp
        def now():
            return time.time()

        self.conn.createscalarfunction("now", now, 0)

        # Pattern matching for process names
        def proc_like(name, pattern):
            import re
            if name is None or pattern is None:
                return False
            return bool(re.search(pattern, str(name), re.IGNORECASE))

        self.conn.createscalarfunction("proc_like", proc_like, 2)

        # Convert unix timestamp to human-readable
        def format_time(timestamp):
            if timestamp is None:
                return ""
            import datetime
            dt = datetime.datetime.fromtimestamp(float(timestamp))
            return dt.strftime('%Y-%m-%d %H:%M:%S')

        self.conn.createscalarfunction("format_time", format_time, 1)

        # Calculate uptime from timestamp
        def uptime_from(start_time):
            if start_time is None:
                return 0
            return time.time() - float(start_time)

        self.conn.createscalarfunction("uptime_from", uptime_from, 1)

    def execute(self, sql: str):
        """Execute SQL and return results"""
        try:
            cursor = self.conn.execute(sql)

            # Try to get description - if cursor is exhausted, get rows first
            try:
                description = cursor.getdescription()
            except Exception as desc_error:
                if "completed execution" in str(desc_error):
                    # Cursor exhausted - this means SELECT returned empty result
                    # Re-execute to get a fresh cursor
                    cursor = self.conn.execute(sql)
                    try:
                        description = cursor.getdescription()
                    except:
                        # Still failing - return empty list for SELECT queries
                        if sql.strip().upper().startswith('SELECT'):
                            return []
                        return {"status": "success", "message": "Command completed"}
                else:
                    raise

            if description:
                # This is a SELECT query - fetch results
                columns = [desc[0] for desc in description]
                rows = list(cursor)  # Convert cursor to list
                # Return as list of dicts (may be empty list)
                return [dict(zip(columns, row)) for row in rows]
            else:
                # No description - non-SELECT query (INSERT, UPDATE, DELETE)
                # Consume the cursor to complete the operation
                list(cursor)
                return {"status": "success", "message": "Command completed"}

        except Exception as e:
            return {"error": str(e), "sql": sql}

    def test_queries(self):
        """Test that all tables work"""
        tests = [
            ("Process count", "SELECT COUNT(*) as count FROM processes"),
            ("Sample processes", "SELECT pid, name, memory_bytes FROM processes LIMIT 5"),
            ("CPU metrics", "SELECT * FROM system WHERE metric LIKE 'cpu%'"),
            ("Disk partitions", "SELECT * FROM disks"),
            ("Network connections", "SELECT * FROM connections LIMIT 5"),
            ("Memory hogs", "SELECT * FROM memory_hogs"),
            ("Listening ports", "SELECT * FROM listening_ports"),
            ("Custom functions", "SELECT format_bytes(1048576) as formatted"),
        ]

        print("=" * 80)
        print("Testing SystemDatabase")
        print("=" * 80)

        for test_name, sql in tests:
            print(f"\n{test_name}:")
            print(f"SQL: {sql}")
            print("-" * 80)

            result = self.execute(sql)

            if isinstance(result, dict) and 'error' in result:
                print(f"ERROR: {result['error']}")
            elif isinstance(result, list) and len(result) > 0:
                # Print first few results
                for i, row in enumerate(result[:5]):
                    print(row)
                if len(result) > 5:
                    print(f"... and {len(result) - 5} more rows")
            else:
                print("No results")

        print("\n" + "=" * 80)
        print("Testing complete!")
        print("=" * 80)


if __name__ == "__main__":
    # Create and test the database
    db = SystemDatabase()
    db.test_queries()

    # Interactive mode
    print("\nEntering interactive mode. Type SQL queries (or 'quit' to exit):")
    print("Example: SELECT * FROM processes LIMIT 5")
    print()

    while True:
        try:
            sql = input("sql> ").strip()

            if not sql:
                continue

            if sql.lower() in ['quit', 'exit', 'q']:
                print("Goodbye!")
                break

            if sql.lower() == 'help':
                print("\nAvailable tables:")
                print("  - processes: Running processes")
                print("  - files: Filesystem (limited to /home, /tmp, /var/log)")
                print("  - connections: Network connections")
                print("  - system: System metrics")
                print("  - disks: Disk partitions")
                print("  - users: Logged-in users")
                print("\nAvailable views:")
                print("  - memory_hogs: Top 10 memory consumers")
                print("  - cpu_hogs: Top 10 CPU consumers")
                print("  - listening_ports: All listening ports")
                print("\nCustom functions:")
                print("  - format_bytes(n): Convert bytes to human-readable")
                print("  - format_time(timestamp): Convert unix timestamp to readable")
                print("  - now(): Current unix timestamp")
                print("  - proc_like(name, pattern): Regex match on process name")
                print()
                continue

            result = db.execute(sql)

            if isinstance(result, dict) and 'error' in result:
                print(f"Error: {result['error']}")
            elif isinstance(result, dict) and 'status' in result:
                print(result['message'])
            elif isinstance(result, list):
                if len(result) == 0:
                    print("No results")
                else:
                    # Print all results
                    for row in result:
                        print(row)
                    print(f"\n{len(result)} rows")
            else:
                print(result)

            print()

        except KeyboardInterrupt:
            print("\n(Use 'quit' to exit)")
            continue
        except EOFError:
            print("\nGoodbye!")
            break
        except Exception as e:
            print(f"Error: {e}")
            import traceback
            traceback.print_exc()
