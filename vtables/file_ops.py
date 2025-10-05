"""
File Operations Virtual Table - File read/write/move/copy via SQL
"""
import os
import shutil
import time
import apsw


class FileOperationsVTable:
    """Virtual table for file operations"""

    def Create(self, db, modulename, dbname, tablename, *args):
        schema = """
        CREATE TABLE file_operations (
            path TEXT PRIMARY KEY,
            operation TEXT,
            content TEXT,
            destination TEXT,
            mode TEXT,
            owner TEXT,
            created INTEGER,
            modified INTEGER,
            size_bytes INTEGER,
            file_exists INTEGER,
            is_directory INTEGER
        )
        """
        return schema, FileOperationsTable()

    Connect = Create


class FileOperationsTable:
    """File operations table implementation"""

    def __init__(self):
        # Store file operation results
        self.operations = {}

    def BestIndex(self, constraints, orderbys):
        """Query planner"""
        # Look for path = ? constraint
        used = []
        for i, constraint in enumerate(constraints):
            if constraint[0] == 0 and constraint[1] == apsw.SQLITE_INDEX_CONSTRAINT_EQ:  # path column
                used.append(i)

        if used:
            return (used, 0, None, False, 1)  # Use constraint, low cost
        return None

    def Open(self):
        """Open cursor"""
        return FileOperationsCursor(self)

    def UpdateInsertRow(self, rowid, fields):
        """Perform file operation (INSERT)"""
        path = fields[0]
        operation = fields[1] if len(fields) > 1 and fields[1] else 'read'
        content = fields[2] if len(fields) > 2 else None
        destination = fields[3] if len(fields) > 3 else None
        mode = fields[4] if len(fields) > 4 else None
        owner = fields[5] if len(fields) > 5 else None

        if not path:
            raise ValueError("Path is required")

        result = {}

        try:
            if operation == 'read':
                # Read file content
                if os.path.isfile(path):
                    with open(path, 'r') as f:
                        content = f.read()
                    result = self._get_file_info(path, content)
                else:
                    raise FileNotFoundError(f"File not found: {path}")

            elif operation == 'write':
                # Write content to file
                if content is None:
                    raise ValueError("Content is required for write operation")

                # Create parent directories if needed
                parent_dir = os.path.dirname(path)
                if parent_dir and not os.path.exists(parent_dir):
                    os.makedirs(parent_dir)

                with open(path, 'w') as f:
                    f.write(content)
                result = self._get_file_info(path, content)

            elif operation == 'append':
                # Append content to file
                if content is None:
                    raise ValueError("Content is required for append operation")

                with open(path, 'a') as f:
                    f.write(content)
                result = self._get_file_info(path)

            elif operation == 'delete':
                # Delete file or directory
                if os.path.isfile(path):
                    os.remove(path)
                    result = {
                        'path': path,
                        'operation': 'delete',
                        'file_exists': 0,
                        'message': f'File deleted: {path}'
                    }
                elif os.path.isdir(path):
                    shutil.rmtree(path)
                    result = {
                        'path': path,
                        'operation': 'delete',
                        'file_exists': 0,
                        'message': f'Directory deleted: {path}'
                    }
                else:
                    raise FileNotFoundError(f"Path not found: {path}")

            elif operation == 'copy':
                # Copy file or directory
                if not destination:
                    raise ValueError("Destination is required for copy operation")

                if os.path.isfile(path):
                    shutil.copy2(path, destination)
                elif os.path.isdir(path):
                    shutil.copytree(path, destination)
                else:
                    raise FileNotFoundError(f"Source not found: {path}")

                result = self._get_file_info(destination)

            elif operation == 'move':
                # Move/rename file or directory
                if not destination:
                    raise ValueError("Destination is required for move operation")

                shutil.move(path, destination)
                result = self._get_file_info(destination)

            elif operation == 'chmod':
                # Change file permissions
                if not mode:
                    raise ValueError("Mode is required for chmod operation")

                # Convert mode string (e.g., '755') to octal
                mode_octal = int(mode, 8)
                os.chmod(path, mode_octal)
                result = self._get_file_info(path)

            elif operation == 'mkdir':
                # Create directory
                os.makedirs(path, exist_ok=True)
                result = self._get_file_info(path)

            elif operation == 'stat':
                # Get file info only
                result = self._get_file_info(path)

            else:
                raise ValueError(f"Unknown operation: {operation}")

            self.operations[path] = result
            return len(self.operations)

        except Exception as e:
            # Store error information
            self.operations[path] = {
                'path': path,
                'operation': operation,
                'error': str(e),
                'file_exists': 0
            }
            return len(self.operations)

    def _get_file_info(self, path, content=None):
        """Get file metadata"""
        if not os.path.exists(path):
            return {
                'path': path,
                'file_exists': 0,
                'is_directory': 0
            }

        stat = os.stat(path)

        info = {
            'path': path,
            'file_exists': 1,
            'is_directory': 1 if os.path.isdir(path) else 0,
            'size_bytes': stat.st_size,
            'created': int(stat.st_ctime),
            'modified': int(stat.st_mtime),
            'mode': oct(stat.st_mode)[-3:]  # Last 3 digits (e.g., '755')
        }

        # Include content if provided or if it's a small text file
        if content is not None:
            info['content'] = content
        elif os.path.isfile(path) and stat.st_size < 1024 * 1024:  # < 1MB
            try:
                with open(path, 'r') as f:
                    info['content'] = f.read()
            except:
                info['content'] = '[binary or unreadable]'

        return info

    def Disconnect(self):
        """Cleanup"""
        pass

    Destroy = Disconnect


class FileOperationsCursor:
    """Cursor for reading file operation results"""

    def __init__(self, table):
        self.table = table
        self.paths = []
        self.row = 0
        self.path_filter = None

    def Filter(self, indexnum, indexstr, constraintargs):
        """Filter results"""
        # If we have a path constraint, only show that one
        if indexnum == 1 and constraintargs:
            self.path_filter = constraintargs[0]
            if self.path_filter in self.table.operations:
                self.paths = [self.path_filter]
            else:
                # Not in cache - try to read file info directly
                if os.path.exists(self.path_filter):
                    info = self.table._get_file_info(self.path_filter)
                    self.table.operations[self.path_filter] = info
                    self.paths = [self.path_filter]
                else:
                    self.paths = []
        else:
            # Show all operations
            self.paths = list(self.table.operations.keys())

        self.row = 0

    def Eof(self):
        """Check if cursor exhausted"""
        return self.row >= len(self.paths)

    def Rowid(self):
        """Return rowid"""
        return self.row

    def Column(self, col):
        """Return column value"""
        if self.row >= len(self.paths):
            return None

        path = self.paths[self.row]
        result = self.table.operations.get(path, {})

        if col == 0:  # path
            return result.get('path', path)
        elif col == 1:  # operation
            return result.get('operation')
        elif col == 2:  # content
            return result.get('content')
        elif col == 3:  # destination
            return result.get('destination')
        elif col == 4:  # mode
            return result.get('mode')
        elif col == 5:  # owner
            return result.get('owner')
        elif col == 6:  # created
            return result.get('created')
        elif col == 7:  # modified
            return result.get('modified')
        elif col == 8:  # size_bytes
            return result.get('size_bytes')
        elif col == 9:  # file_exists
            return result.get('file_exists', 1)
        elif col == 10:  # is_directory
            return result.get('is_directory', 0)

        return None

    def Next(self):
        """Move to next row"""
        self.row += 1

    def Close(self):
        """Close cursor"""
        pass
