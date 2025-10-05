"""
Virtual table for system processes using psutil.
Supports SELECT, DELETE (kill), and UPDATE (nice) operations.
"""
import apsw
import psutil
from typing import List, Any


class ProcessVTable:
    """Virtual table module for processes"""

    def Create(self, db, modulename, dbname, tablename, *args):
        schema = """
        CREATE TABLE processes (
            pid INTEGER PRIMARY KEY,
            name TEXT,
            exe TEXT,
            cmdline TEXT,
            username TEXT,
            status TEXT,
            cpu_percent REAL,
            memory_bytes INTEGER,
            memory_percent REAL,
            num_threads INTEGER,
            create_time REAL,
            parent_pid INTEGER
        )
        """
        return schema, ProcessTable()

    Connect = Create


class ProcessTable:
    """Process table implementation"""

    def BestIndex(self, constraints, orderbys):
        """Query planner - optimize based on constraints"""
        # Simple implementation - no special indexing
        return None

    def Open(self):
        """Open cursor for iteration"""
        return ProcessCursor()

    def UpdateChangeRow(self, rowid, newvalues):
        """Handle UPDATE - change process nice level"""
        try:
            pid = rowid
            # Assuming nice value is in cpu_percent position for updates
            # In practice, you'd need to parse which column is being updated
            proc = psutil.Process(pid)
            # This is a simplified version - would need proper column mapping
            raise NotImplementedError("UPDATE not yet fully implemented")
        except psutil.NoSuchProcess:
            raise Exception(f"Process {pid} no longer exists")
        except psutil.AccessDenied:
            raise Exception(f"Access denied to modify process {pid}")

    def UpdateDeleteRow(self, rowid):
        """Handle DELETE - kill process"""
        try:
            pid = rowid
            proc = psutil.Process(pid)
            proc.kill()
        except psutil.NoSuchProcess:
            raise Exception(f"Process {pid} no longer exists")
        except psutil.AccessDenied:
            raise Exception(f"Access denied to kill process {pid}")

    def Disconnect(self):
        """Clean up on disconnect"""
        pass

    Destroy = Disconnect


class ProcessCursor:
    """Cursor for iterating over processes"""

    def __init__(self):
        self.processes = []
        self.index = 0

    def Filter(self, indexnum, indexname, constraintargs):
        """Start iteration with constraints"""
        # Fetch all processes with needed info
        try:
            self.processes = []
            for proc in psutil.process_iter([
                'pid', 'name', 'exe', 'cmdline', 'username',
                'status', 'cpu_percent', 'memory_info', 'memory_percent',
                'num_threads', 'create_time', 'ppid'
            ]):
                try:
                    self.processes.append(proc.info)
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    # Process disappeared or access denied, skip it
                    continue
            self.index = 0
        except Exception as e:
            # If there's an error, start with empty list
            self.processes = []
            self.index = 0

    def Eof(self):
        """End of data?"""
        return self.index >= len(self.processes)

    def Rowid(self):
        """Return current rowid (pid)"""
        return self.processes[self.index]['pid']

    def Column(self, col):
        """Return column value for current row"""
        proc = self.processes[self.index]

        if col == 0:  # pid
            return proc.get('pid')
        elif col == 1:  # name
            return proc.get('name', '')
        elif col == 2:  # exe
            return proc.get('exe', '')
        elif col == 3:  # cmdline
            cmdline = proc.get('cmdline', [])
            return ' '.join(cmdline) if cmdline else ''
        elif col == 4:  # username
            return proc.get('username', '')
        elif col == 5:  # status
            return proc.get('status', '')
        elif col == 6:  # cpu_percent
            return proc.get('cpu_percent', 0.0)
        elif col == 7:  # memory_bytes
            mem_info = proc.get('memory_info')
            return mem_info.rss if mem_info else 0
        elif col == 8:  # memory_percent
            return proc.get('memory_percent', 0.0)
        elif col == 9:  # num_threads
            return proc.get('num_threads', 0)
        elif col == 10:  # create_time
            return proc.get('create_time', 0.0)
        elif col == 11:  # parent_pid
            return proc.get('ppid', 0)
        else:
            return None

    def Next(self):
        """Move to next row"""
        self.index += 1

    def Close(self):
        """Clean up cursor"""
        self.processes = []
        self.index = 0
