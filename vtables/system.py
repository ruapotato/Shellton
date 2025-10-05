"""
Virtual table for system information and metrics.
Read-only view of system stats.
"""
import apsw
import psutil
import platform
import sys
import time


class SystemVTable:
    """Virtual table module for system information"""

    def Create(self, db, modulename, dbname, tablename, *args):
        schema = """
        CREATE TABLE system (
            metric TEXT PRIMARY KEY,
            value TEXT,
            unit TEXT
        )
        """
        return schema, SystemTable()

    Connect = Create


class SystemTable:
    """System information table implementation"""

    def __init__(self):
        self.cache = {}
        self.cache_time = 0
        self.cache_ttl = 1.0  # 1 second cache

    def BestIndex(self, constraints, orderbys):
        """Query planner"""
        return None

    def Open(self):
        """Open cursor for iteration"""
        return SystemCursor(self)

    def Disconnect(self):
        """Clean up on disconnect"""
        pass

    Destroy = Disconnect

    def get_metrics(self):
        """Get system metrics with caching"""
        current_time = time.time()

        # Return cached data if still fresh
        if self.cache and (current_time - self.cache_time) < self.cache_ttl:
            return self.cache

        # Refresh cache
        metrics = {}

        # CPU metrics
        try:
            cpu_count = psutil.cpu_count(logical=True)
            cpu_count_physical = psutil.cpu_count(logical=False)
            cpu_percent = psutil.cpu_percent(interval=0.1)
            cpu_freq = psutil.cpu_freq()

            metrics['cpu_count'] = (str(cpu_count), 'cores')
            metrics['cpu_count_physical'] = (str(cpu_count_physical), 'cores')
            metrics['cpu_percent'] = (f"{cpu_percent:.2f}", '%')
            if cpu_freq:
                metrics['cpu_freq_current'] = (f"{cpu_freq.current:.2f}", 'MHz')
                metrics['cpu_freq_min'] = (f"{cpu_freq.min:.2f}", 'MHz')
                metrics['cpu_freq_max'] = (f"{cpu_freq.max:.2f}", 'MHz')
        except Exception:
            pass

        # Memory metrics
        try:
            mem = psutil.virtual_memory()
            metrics['memory_total'] = (str(mem.total), 'bytes')
            metrics['memory_available'] = (str(mem.available), 'bytes')
            metrics['memory_used'] = (str(mem.used), 'bytes')
            metrics['memory_percent'] = (f"{mem.percent:.2f}", '%')
            metrics['memory_free'] = (str(mem.free), 'bytes')
        except Exception:
            pass

        # Swap metrics
        try:
            swap = psutil.swap_memory()
            metrics['swap_total'] = (str(swap.total), 'bytes')
            metrics['swap_used'] = (str(swap.used), 'bytes')
            metrics['swap_free'] = (str(swap.free), 'bytes')
            metrics['swap_percent'] = (f"{swap.percent:.2f}", '%')
        except Exception:
            pass

        # Boot time and uptime
        try:
            boot_time = psutil.boot_time()
            uptime_seconds = current_time - boot_time
            metrics['boot_time'] = (str(boot_time), 'unix_timestamp')
            metrics['uptime'] = (str(uptime_seconds), 'seconds')
        except Exception:
            pass

        # Platform information
        try:
            metrics['platform'] = (platform.system(), 'name')
            metrics['platform_release'] = (platform.release(), 'version')
            metrics['platform_version'] = (platform.version(), 'string')
            metrics['hostname'] = (platform.node(), 'name')
            metrics['architecture'] = (platform.machine(), 'arch')
            metrics['python_version'] = (sys.version.split()[0], 'version')
        except Exception:
            pass

        # Disk I/O counters (system-wide)
        try:
            disk_io = psutil.disk_io_counters()
            if disk_io:
                metrics['disk_read_bytes'] = (str(disk_io.read_bytes), 'bytes')
                metrics['disk_write_bytes'] = (str(disk_io.write_bytes), 'bytes')
                metrics['disk_read_count'] = (str(disk_io.read_count), 'operations')
                metrics['disk_write_count'] = (str(disk_io.write_count), 'operations')
        except Exception:
            pass

        # Network I/O counters (system-wide)
        try:
            net_io = psutil.net_io_counters()
            if net_io:
                metrics['network_bytes_sent'] = (str(net_io.bytes_sent), 'bytes')
                metrics['network_bytes_recv'] = (str(net_io.bytes_recv), 'bytes')
                metrics['network_packets_sent'] = (str(net_io.packets_sent), 'packets')
                metrics['network_packets_recv'] = (str(net_io.packets_recv), 'packets')
        except Exception:
            pass

        self.cache = metrics
        self.cache_time = current_time
        return metrics


class SystemCursor:
    """Cursor for iterating over system metrics"""

    def __init__(self, table):
        self.table = table
        self.metrics = []
        self.index = 0

    def Filter(self, indexnum, indexname, constraintargs):
        """Start iteration - get all metrics"""
        metrics_dict = self.table.get_metrics()

        # Convert to list of tuples
        self.metrics = [
            (metric, value, unit)
            for metric, (value, unit) in metrics_dict.items()
        ]
        self.index = 0

    def Eof(self):
        """End of data?"""
        return self.index >= len(self.metrics)

    def Rowid(self):
        """Return current rowid (index)"""
        return self.index

    def Column(self, col):
        """Return column value for current row"""
        metric, value, unit = self.metrics[self.index]

        if col == 0:  # metric
            return metric
        elif col == 1:  # value
            return value
        elif col == 2:  # unit
            return unit
        else:
            return None

    def Next(self):
        """Move to next row"""
        self.index += 1

    def Close(self):
        """Clean up cursor"""
        self.metrics = []
        self.index = 0
