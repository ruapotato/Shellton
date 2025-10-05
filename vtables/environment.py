"""
Environment Virtual Table - Environment variable management via SQL
"""
import os
import apsw


class EnvironmentVTable:
    """Virtual table for environment variables"""

    def Create(self, db, modulename, dbname, tablename, *args):
        schema = """
        CREATE TABLE environment (
            name TEXT PRIMARY KEY,
            value TEXT,
            scope TEXT
        )
        """
        return schema, EnvironmentTable()

    Connect = Create


class EnvironmentTable:
    """Environment table implementation"""

    def __init__(self):
        # Track session-level variables (not persisted to actual environment)
        self.session_vars = {}

    def BestIndex(self, constraints, orderbys):
        """Query planner"""
        # Look for name = ? constraint
        used_constraints = []
        for i, constraint in enumerate(constraints):
            if constraint[0] == 0 and constraint[1] == apsw.SQLITE_INDEX_CONSTRAINT_EQ:  # name column
                used_constraints.append(i)

        if used_constraints:
            # Return tuple: (constraint_usage, index_num, index_str, already_ordered, estimated_cost)
            constraint_usage = [(i if i in used_constraints else None) for i in range(len(constraints))]
            return (constraint_usage, 1, None, False, 1)

        # No constraints - return None or proper empty result
        return ([None] * len(constraints), 0, None, False, 100000)

    def Open(self):
        """Open cursor"""
        return EnvironmentCursor(self)

    def UpdateInsertRow(self, rowid, fields):
        """Set environment variable (INSERT)"""
        name = fields[0]
        value = fields[1] if len(fields) > 1 else ""
        scope = fields[2] if len(fields) > 2 and fields[2] else "session"

        if not name:
            raise ValueError("Variable name is required")

        if scope == "system":
            # Set actual environment variable
            os.environ[name] = str(value) if value else ""
        else:
            # Session-level only (not in actual environment)
            self.session_vars[name] = str(value) if value else ""

        return hash(name) & 0x7FFFFFFF  # Return a valid rowid

    def UpdateChangeRow(self, rowid, newrowid, fields):
        """Update environment variable (UPDATE)"""
        return self.UpdateInsertRow(newrowid, fields)

    def UpdateDeleteRow(self, rowid):
        """Delete environment variable (DELETE)"""
        # This is tricky - we need to track what we're deleting
        # For now, we'll handle this in the cursor
        pass

    def Disconnect(self):
        """Cleanup"""
        pass

    Destroy = Disconnect


class EnvironmentCursor:
    """Cursor for environment variables"""

    def __init__(self, table):
        self.table = table
        self.vars = []
        self.row = 0
        self.name_filter = None

    def Filter(self, indexnum, indexstr, constraintargs):
        """Filter environment variables"""
        self.vars = []

        if indexnum == 1 and constraintargs:
            # Specific variable requested
            self.name_filter = constraintargs[0]

            # Check session vars first
            if self.name_filter in self.table.session_vars:
                self.vars.append({
                    'name': self.name_filter,
                    'value': self.table.session_vars[self.name_filter],
                    'scope': 'session'
                })
            # Check system environment
            elif self.name_filter in os.environ:
                self.vars.append({
                    'name': self.name_filter,
                    'value': os.environ[self.name_filter],
                    'scope': 'system'
                })
        else:
            # Return all variables
            # Session vars
            for name, value in self.table.session_vars.items():
                self.vars.append({
                    'name': name,
                    'value': value,
                    'scope': 'session'
                })

            # System environment vars
            for name, value in os.environ.items():
                # Skip if already in session vars
                if name not in self.table.session_vars:
                    self.vars.append({
                        'name': name,
                        'value': value,
                        'scope': 'system'
                    })

        self.row = 0

    def Eof(self):
        """Check if cursor exhausted"""
        return self.row >= len(self.vars)

    def Rowid(self):
        """Return rowid"""
        return self.row

    def Column(self, col):
        """Return column value"""
        if self.row >= len(self.vars):
            return None

        var = self.vars[self.row]

        if col == 0:  # name
            return var['name']
        elif col == 1:  # value
            return var['value']
        elif col == 2:  # scope
            return var['scope']

        return None

    def Next(self):
        """Move to next row"""
        self.row += 1

    def Close(self):
        """Close cursor"""
        pass
