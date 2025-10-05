"""
Virtual table for logged-in users.
Read-only view of active user sessions.
"""
import apsw
import psutil


class UserVTable:
    """Virtual table module for logged-in users"""

    def Create(self, db, modulename, dbname, tablename, *args):
        schema = """
        CREATE TABLE users (
            username TEXT,
            terminal TEXT,
            host TEXT,
            started_time REAL,
            pid INTEGER
        )
        """
        return schema, UserTable()

    Connect = Create


class UserTable:
    """User table implementation"""

    def BestIndex(self, constraints, orderbys):
        """Query planner"""
        return None

    def Open(self):
        """Open cursor for iteration"""
        return UserCursor()

    def Disconnect(self):
        """Clean up on disconnect"""
        pass

    Destroy = Disconnect


class UserCursor:
    """Cursor for iterating over logged-in users"""

    def __init__(self):
        self.users = []
        self.index = 0

    def Filter(self, indexnum, indexname, constraintargs):
        """Start iteration - get all logged-in users"""
        self.users = []
        self.index = 0

        try:
            # Get all logged-in users
            users = psutil.users()

            for user in users:
                self.users.append({
                    'username': user.name,
                    'terminal': user.terminal if user.terminal else '',
                    'host': user.host if user.host else '',
                    'started_time': user.started,
                    'pid': user.pid if hasattr(user, 'pid') and user.pid else 0
                })
        except Exception:
            # If we can't get users, return empty list
            pass

    def Eof(self):
        """End of data?"""
        return self.index >= len(self.users)

    def Rowid(self):
        """Return current rowid (index)"""
        return self.index

    def Column(self, col):
        """Return column value for current row"""
        user = self.users[self.index]

        if col == 0:  # username
            return user['username']
        elif col == 1:  # terminal
            return user['terminal']
        elif col == 2:  # host
            return user['host']
        elif col == 3:  # started_time
            return user['started_time']
        elif col == 4:  # pid
            return user['pid']
        else:
            return None

    def Next(self):
        """Move to next row"""
        self.index += 1

    def Close(self):
        """Clean up cursor"""
        self.users = []
        self.index = 0
