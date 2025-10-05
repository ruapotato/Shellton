"""
Virtual table for disk partitions and usage.
Read-only view of mounted partitions.
"""
import apsw
import psutil


class DiskVTable:
    """Virtual table module for disk partitions"""

    def Create(self, db, modulename, dbname, tablename, *args):
        schema = """
        CREATE TABLE disks (
            device TEXT,
            mountpoint TEXT PRIMARY KEY,
            fstype TEXT,
            total_bytes INTEGER,
            used_bytes INTEGER,
            free_bytes INTEGER,
            percent_used REAL
        )
        """
        return schema, DiskTable()

    Connect = Create


class DiskTable:
    """Disk partition table implementation"""

    def BestIndex(self, constraints, orderbys):
        """Query planner"""
        return None

    def Open(self):
        """Open cursor for iteration"""
        return DiskCursor()

    def Disconnect(self):
        """Clean up on disconnect"""
        pass

    Destroy = Disconnect


class DiskCursor:
    """Cursor for iterating over disk partitions"""

    def __init__(self):
        self.partitions = []
        self.index = 0

    def Filter(self, indexnum, indexname, constraintargs):
        """Start iteration - get all partitions"""
        self.partitions = []
        self.index = 0

        try:
            # Get all disk partitions
            partitions = psutil.disk_partitions(all=False)

            for part in partitions:
                try:
                    # Get usage stats for this partition
                    usage = psutil.disk_usage(part.mountpoint)

                    self.partitions.append({
                        'device': part.device,
                        'mountpoint': part.mountpoint,
                        'fstype': part.fstype,
                        'total_bytes': usage.total,
                        'used_bytes': usage.used,
                        'free_bytes': usage.free,
                        'percent_used': usage.percent
                    })
                except (PermissionError, OSError):
                    # Skip partitions we can't access
                    continue
        except Exception:
            # If we can't get partitions, return empty list
            pass

    def Eof(self):
        """End of data?"""
        return self.index >= len(self.partitions)

    def Rowid(self):
        """Return current rowid (mountpoint)"""
        return self.partitions[self.index]['mountpoint']

    def Column(self, col):
        """Return column value for current row"""
        part = self.partitions[self.index]

        if col == 0:  # device
            return part['device']
        elif col == 1:  # mountpoint
            return part['mountpoint']
        elif col == 2:  # fstype
            return part['fstype']
        elif col == 3:  # total_bytes
            return part['total_bytes']
        elif col == 4:  # used_bytes
            return part['used_bytes']
        elif col == 5:  # free_bytes
            return part['free_bytes']
        elif col == 6:  # percent_used
            return part['percent_used']
        else:
            return None

    def Next(self):
        """Move to next row"""
        self.index += 1

    def Close(self):
        """Clean up cursor"""
        self.partitions = []
        self.index = 0
