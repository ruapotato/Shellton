"""
Virtual table for network connections.
Read-only view of active network connections.
"""
import apsw
import psutil


class NetworkVTable:
    """Virtual table module for network connections"""

    def Create(self, db, modulename, dbname, tablename, *args):
        schema = """
        CREATE TABLE connections (
            fd INTEGER,
            family TEXT,
            type TEXT,
            local_addr TEXT,
            local_port INTEGER,
            remote_addr TEXT,
            remote_port INTEGER,
            status TEXT,
            pid INTEGER
        )
        """
        return schema, NetworkTable()

    Connect = Create


class NetworkTable:
    """Network connection table implementation"""

    def BestIndex(self, constraints, orderbys):
        """Query planner"""
        return None

    def Open(self):
        """Open cursor for iteration"""
        return NetworkCursor()

    def Disconnect(self):
        """Clean up on disconnect"""
        pass

    Destroy = Disconnect


class NetworkCursor:
    """Cursor for iterating over network connections"""

    def __init__(self):
        self.connections = []
        self.index = 0

    def Filter(self, indexnum, indexname, constraintargs):
        """Start iteration - get all connections"""
        self.connections = []
        self.index = 0

        try:
            # Get all inet connections (IPv4 and IPv6)
            conns = psutil.net_connections(kind='inet')

            for conn in conns:
                try:
                    # Map family constants to strings
                    family_map = {
                        2: 'AF_INET',
                        10: 'AF_INET6',
                        1: 'AF_UNIX',
                    }
                    family = family_map.get(conn.family, f'UNKNOWN({conn.family})')

                    # Map type constants to strings
                    type_map = {
                        1: 'SOCK_STREAM',
                        2: 'SOCK_DGRAM',
                        3: 'SOCK_RAW',
                    }
                    conn_type = type_map.get(conn.type, f'UNKNOWN({conn.type})')

                    # Extract local address and port
                    local_addr = conn.laddr.ip if conn.laddr else ''
                    local_port = conn.laddr.port if conn.laddr else 0

                    # Extract remote address and port
                    remote_addr = conn.raddr.ip if conn.raddr else ''
                    remote_port = conn.raddr.port if conn.raddr else 0

                    self.connections.append({
                        'fd': conn.fd if conn.fd else -1,
                        'family': family,
                        'type': conn_type,
                        'local_addr': local_addr,
                        'local_port': local_port,
                        'remote_addr': remote_addr,
                        'remote_port': remote_port,
                        'status': conn.status,
                        'pid': conn.pid if conn.pid else 0
                    })
                except (AttributeError, psutil.AccessDenied):
                    # Skip connections we can't fully read
                    continue
        except psutil.AccessDenied:
            # If we can't get connections, return empty list
            pass

    def Eof(self):
        """End of data?"""
        return self.index >= len(self.connections)

    def Rowid(self):
        """Return current rowid (index)"""
        return self.index

    def Column(self, col):
        """Return column value for current row"""
        conn = self.connections[self.index]

        if col == 0:  # fd
            return conn['fd']
        elif col == 1:  # family
            return conn['family']
        elif col == 2:  # type
            return conn['type']
        elif col == 3:  # local_addr
            return conn['local_addr']
        elif col == 4:  # local_port
            return conn['local_port']
        elif col == 5:  # remote_addr
            return conn['remote_addr']
        elif col == 6:  # remote_port
            return conn['remote_port']
        elif col == 7:  # status
            return conn['status']
        elif col == 8:  # pid
            return conn['pid']
        else:
            return None

    def Next(self):
        """Move to next row"""
        self.index += 1

    def Close(self):
        """Clean up cursor"""
        self.connections = []
        self.index = 0
