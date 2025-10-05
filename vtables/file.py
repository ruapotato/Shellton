"""
Virtual table for filesystem access.
Supports SELECT, DELETE, and limited INSERT/UPDATE operations.
"""
import apsw
import os
import pwd
import grp
import shutil
from pathlib import Path
from typing import List


class FileVTable:
    """Virtual table module for files"""

    def Create(self, db, modulename, dbname, tablename, *args):
        schema = """
        CREATE TABLE files (
            path TEXT PRIMARY KEY,
            name TEXT,
            parent_directory TEXT,
            size INTEGER,
            is_directory BOOLEAN,
            is_file BOOLEAN,
            is_symlink BOOLEAN,
            permissions TEXT,
            owner TEXT,
            group_name TEXT,
            modified_time REAL,
            access_time REAL,
            created_time REAL,
            extension TEXT
        )
        """
        return schema, FileTable()

    Connect = Create


class FileTable:
    """File table implementation"""

    def BestIndex(self, constraints, orderbys):
        """Query planner"""
        return None

    def Open(self):
        """Open cursor for iteration"""
        return FileCursor()

    def UpdateDeleteRow(self, rowid):
        """Handle DELETE - remove file or directory"""
        # rowid is the path for files
        path_str = rowid
        try:
            path = Path(path_str)
            if path.is_dir():
                shutil.rmtree(path)
            else:
                path.unlink()
        except Exception as e:
            raise Exception(f"Failed to delete {path_str}: {str(e)}")

    def UpdateInsertRow(self, rowid, newvalues):
        """Handle INSERT - create file or directory"""
        # newvalues[0] is path, newvalues[4] is is_directory
        path_str = newvalues[0]
        is_directory = newvalues[4] if len(newvalues) > 4 else False

        try:
            path = Path(path_str)
            if is_directory:
                path.mkdir(parents=True, exist_ok=True)
            else:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.touch()
        except Exception as e:
            raise Exception(f"Failed to create {path_str}: {str(e)}")

    def Disconnect(self):
        """Clean up on disconnect"""
        pass

    Destroy = Disconnect


class FileCursor:
    """Cursor for iterating over files"""

    def __init__(self):
        self.files = []
        self.index = 0
        # Default search paths to avoid scanning entire filesystem
        self.search_paths = ['/home', '/tmp', '/var/log']

    def Filter(self, indexnum, indexname, constraintargs):
        """Start iteration - scan filesystem"""
        # In production, would parse constraints to limit search scope
        # For now, scan limited directories
        self.files = []
        self.index = 0

        # Scan default paths (limit depth for performance)
        for search_path in self.search_paths:
            if os.path.exists(search_path):
                try:
                    self._scan_directory(search_path, max_depth=3, current_depth=0)
                except Exception:
                    # Skip directories we can't access
                    continue

    def _scan_directory(self, directory, max_depth=3, current_depth=0):
        """Recursively scan directory"""
        if current_depth > max_depth:
            return

        try:
            with os.scandir(directory) as entries:
                for entry in entries:
                    try:
                        file_info = self._get_file_info(entry.path)
                        if file_info:
                            self.files.append(file_info)

                        # Recurse into directories
                        if entry.is_dir(follow_symlinks=False):
                            self._scan_directory(entry.path, max_depth, current_depth + 1)
                    except (PermissionError, OSError):
                        # Skip files/dirs we can't access
                        continue
        except (PermissionError, OSError):
            pass

    def _get_file_info(self, path_str):
        """Get file information"""
        try:
            path = Path(path_str)
            stat = path.stat()

            # Get owner and group
            try:
                owner = pwd.getpwuid(stat.st_uid).pw_name
            except KeyError:
                owner = str(stat.st_uid)

            try:
                group = grp.getgrgid(stat.st_gid).gr_name
            except KeyError:
                group = str(stat.st_gid)

            return {
                'path': str(path),
                'name': path.name,
                'parent_directory': str(path.parent),
                'size': stat.st_size,
                'is_directory': path.is_dir(),
                'is_file': path.is_file(),
                'is_symlink': path.is_symlink(),
                'permissions': oct(stat.st_mode)[-3:],
                'owner': owner,
                'group_name': group,
                'modified_time': stat.st_mtime,
                'access_time': stat.st_atime,
                'created_time': stat.st_ctime,
                'extension': path.suffix
            }
        except Exception:
            return None

    def Eof(self):
        """End of data?"""
        return self.index >= len(self.files)

    def Rowid(self):
        """Return current rowid (path)"""
        return self.files[self.index]['path']

    def Column(self, col):
        """Return column value for current row"""
        file_info = self.files[self.index]

        if col == 0:  # path
            return file_info['path']
        elif col == 1:  # name
            return file_info['name']
        elif col == 2:  # parent_directory
            return file_info['parent_directory']
        elif col == 3:  # size
            return file_info['size']
        elif col == 4:  # is_directory
            return 1 if file_info['is_directory'] else 0
        elif col == 5:  # is_file
            return 1 if file_info['is_file'] else 0
        elif col == 6:  # is_symlink
            return 1 if file_info['is_symlink'] else 0
        elif col == 7:  # permissions
            return file_info['permissions']
        elif col == 8:  # owner
            return file_info['owner']
        elif col == 9:  # group_name
            return file_info['group_name']
        elif col == 10:  # modified_time
            return file_info['modified_time']
        elif col == 11:  # access_time
            return file_info['access_time']
        elif col == 12:  # created_time
            return file_info['created_time']
        elif col == 13:  # extension
            return file_info['extension']
        else:
            return None

    def Next(self):
        """Move to next row"""
        self.index += 1

    def Close(self):
        """Clean up cursor"""
        self.files = []
        self.index = 0
