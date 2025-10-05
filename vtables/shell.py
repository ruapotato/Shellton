"""
Shell Commands Virtual Table - Execute arbitrary bash commands via SQL
"""
import subprocess
import time
import json
import os
import apsw


class ShellCommandsVTable:
    """Virtual table for executing shell commands"""

    def Create(self, db, modulename, dbname, tablename, *args):
        schema = """
        CREATE TABLE shell_commands (
            command TEXT,
            stdout TEXT,
            stderr TEXT,
            exit_code INTEGER,
            execution_time_ms INTEGER,
            working_directory TEXT,
            environment TEXT,
            timeout_ms INTEGER,
            dry_run INTEGER
        )
        """
        return schema, ShellCommandsTable()

    Connect = Create


class ShellCommandsTable:
    """Shell commands table implementation"""

    def BestIndex(self, constraints, orderbys):
        """Query planner - we scan all results"""
        return None

    def Open(self):
        """Open a cursor"""
        return ShellCommandsCursor()

    def Disconnect(self):
        """Cleanup"""
        pass

    Destroy = Disconnect


class ShellCommandsCursor:
    """Cursor for shell command execution"""

    def Filter(self, *args):
        """Reset cursor - commands are executed on-demand during Column()"""
        self.row = 0
        self.eof = False

        # Store command execution parameters
        self.command = None
        self.working_dir = None
        self.env = None
        self.timeout_ms = 30000  # Default 30s
        self.dry_run = False

        # Results
        self.stdout = ""
        self.stderr = ""
        self.exit_code = None
        self.execution_time_ms = 0

    def Eof(self):
        """Check if cursor is exhausted"""
        return self.eof

    def Rowid(self):
        """Return current rowid"""
        return self.row

    def Column(self, col):
        """Return column value"""
        if col == 0:  # command
            return self.command
        elif col == 1:  # stdout
            return self.stdout
        elif col == 2:  # stderr
            return self.stderr
        elif col == 3:  # exit_code
            return self.exit_code
        elif col == 4:  # execution_time_ms
            return self.execution_time_ms
        elif col == 5:  # working_directory
            return self.working_dir
        elif col == 6:  # environment
            return json.dumps(self.env) if self.env else None
        elif col == 7:  # timeout_ms
            return self.timeout_ms
        elif col == 8:  # dry_run
            return 1 if self.dry_run else 0
        return None

    def Next(self):
        """Move to next row"""
        self.eof = True

    def Close(self):
        """Close cursor"""
        pass


class ShellCommandsWritableVTable:
    """Writable virtual table for executing shell commands"""

    def Create(self, db, modulename, dbname, tablename, *args):
        schema = """
        CREATE TABLE shell_commands (
            command TEXT PRIMARY KEY,
            stdout TEXT,
            stderr TEXT,
            exit_code INTEGER,
            execution_time_ms INTEGER,
            working_directory TEXT,
            environment TEXT,
            timeout_ms INTEGER,
            dry_run INTEGER
        )
        """
        return schema, ShellCommandsWritableTable()

    Connect = Create


class ShellCommandsWritableTable:
    """Writable shell commands table"""

    def __init__(self):
        # Store executed commands and their results
        self.executions = {}

    def BestIndex(self, constraints, orderbys):
        """Query planner"""
        # Look for command = ? constraint
        used = []
        for i, constraint in enumerate(constraints):
            if constraint[0] == 0 and constraint[1] == apsw.SQLITE_INDEX_CONSTRAINT_EQ:  # command column
                used.append(i)

        if used:
            return (used, 0, None, False, 1)  # Use constraint, low cost
        return None

    def Open(self):
        """Open cursor"""
        return ShellCommandsWritableCursor(self)

    def UpdateInsertRow(self, rowid, fields):
        """Execute a shell command (INSERT)"""
        command = fields[0]
        working_dir = fields[5] if len(fields) > 5 and fields[5] else os.getcwd()
        env_json = fields[6] if len(fields) > 6 and fields[6] else None
        timeout_ms = fields[7] if len(fields) > 7 and fields[7] else 30000
        dry_run = fields[8] if len(fields) > 8 and fields[8] else 0

        if not command:
            raise ValueError("Command is required")

        # Parse environment
        env = None
        if env_json:
            try:
                env = json.loads(env_json)
                # Merge with current environment
                full_env = os.environ.copy()
                full_env.update(env)
                env = full_env
            except json.JSONDecodeError:
                raise ValueError("Invalid JSON in environment field")

        # Dry run mode - just validate but don't execute
        if dry_run:
            self.executions[command] = {
                'stdout': f'[DRY RUN] Would execute: {command}',
                'stderr': '',
                'exit_code': 0,
                'execution_time_ms': 0,
                'working_directory': working_dir,
                'environment': env_json,
                'timeout_ms': timeout_ms,
                'dry_run': 1
            }
            return len(self.executions)

        # Execute the command
        start_time = time.time()

        try:
            result = subprocess.run(
                command,
                shell=True,
                capture_output=True,
                text=True,
                cwd=working_dir,
                env=env,
                timeout=timeout_ms / 1000.0
            )

            execution_time_ms = int((time.time() - start_time) * 1000)

            self.executions[command] = {
                'stdout': result.stdout,
                'stderr': result.stderr,
                'exit_code': result.returncode,
                'execution_time_ms': execution_time_ms,
                'working_directory': working_dir,
                'environment': env_json,
                'timeout_ms': timeout_ms,
                'dry_run': 0
            }

        except subprocess.TimeoutExpired:
            execution_time_ms = int((time.time() - start_time) * 1000)
            self.executions[command] = {
                'stdout': '',
                'stderr': f'Command timed out after {timeout_ms}ms',
                'exit_code': -1,
                'execution_time_ms': execution_time_ms,
                'working_directory': working_dir,
                'environment': env_json,
                'timeout_ms': timeout_ms,
                'dry_run': 0
            }
        except Exception as e:
            execution_time_ms = int((time.time() - start_time) * 1000)
            self.executions[command] = {
                'stdout': '',
                'stderr': str(e),
                'exit_code': -2,
                'execution_time_ms': execution_time_ms,
                'working_directory': working_dir,
                'environment': env_json,
                'timeout_ms': timeout_ms,
                'dry_run': 0
            }

        return len(self.executions)

    def Disconnect(self):
        """Cleanup"""
        pass

    Destroy = Disconnect


class ShellCommandsWritableCursor:
    """Cursor for reading shell command execution results"""

    def __init__(self, table):
        self.table = table
        self.commands = []
        self.row = 0
        self.command_filter = None

    def Filter(self, indexnum, indexstr, constraintargs):
        """Filter results"""
        # If we have a command constraint, only show that one
        if indexnum == 1 and constraintargs:
            self.command_filter = constraintargs[0]
            if self.command_filter in self.table.executions:
                self.commands = [self.command_filter]
            else:
                self.commands = []
        else:
            # Show all executions
            self.commands = list(self.table.executions.keys())

        self.row = 0

    def Eof(self):
        """Check if cursor exhausted"""
        return self.row >= len(self.commands)

    def Rowid(self):
        """Return rowid"""
        return self.row

    def Column(self, col):
        """Return column value"""
        if self.row >= len(self.commands):
            return None

        command = self.commands[self.row]
        result = self.table.executions[command]

        if col == 0:  # command
            return command
        elif col == 1:  # stdout
            return result['stdout']
        elif col == 2:  # stderr
            return result['stderr']
        elif col == 3:  # exit_code
            return result['exit_code']
        elif col == 4:  # execution_time_ms
            return result['execution_time_ms']
        elif col == 5:  # working_directory
            return result['working_directory']
        elif col == 6:  # environment
            return result['environment']
        elif col == 7:  # timeout_ms
            return result['timeout_ms']
        elif col == 8:  # dry_run
            return result['dry_run']

        return None

    def Next(self):
        """Move to next row"""
        self.row += 1

    def Close(self):
        """Close cursor"""
        pass
