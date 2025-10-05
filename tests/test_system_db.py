"""
Comprehensive tests for the SystemDatabase and virtual tables.
"""
import pytest
import sys
import os
import time
import subprocess

# Add parent directory to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from system_db import SystemDatabase


class TestSystemDatabase:
    """Test suite for SystemDatabase"""

    @pytest.fixture
    def db(self):
        """Create a fresh database for each test"""
        return SystemDatabase()

    def test_database_initialization(self, db):
        """Test that database initializes without errors"""
        assert db.conn is not None

    def test_process_table_exists(self, db):
        """Test that processes table is queryable"""
        result = db.execute("SELECT COUNT(*) as count FROM processes")
        assert isinstance(result, list)
        assert len(result) > 0
        assert 'count' in result[0]
        assert result[0]['count'] > 0  # Should have at least some processes

    def test_process_table_columns(self, db):
        """Test that process table has expected columns"""
        result = db.execute("SELECT * FROM processes LIMIT 1")
        assert len(result) > 0

        expected_columns = {
            'pid', 'name', 'exe', 'cmdline', 'username',
            'status', 'cpu_percent', 'memory_bytes', 'memory_percent',
            'num_threads', 'create_time', 'parent_pid'
        }

        assert set(result[0].keys()) == expected_columns

    def test_process_filter_by_memory(self, db):
        """Test filtering processes by memory"""
        result = db.execute("SELECT * FROM processes WHERE memory_bytes > 1000000")

        for proc in result:
            assert proc['memory_bytes'] > 1000000

    def test_process_filter_by_pid(self, db):
        """Test filtering by specific PID"""
        # Get current process PID
        current_pid = os.getpid()
        result = db.execute(f"SELECT * FROM processes WHERE pid = {current_pid}")

        assert len(result) == 1
        assert result[0]['pid'] == current_pid

    def test_process_delete(self, db):
        """Test killing a process via DELETE"""
        # Create a dummy process
        proc = subprocess.Popen(['sleep', '60'])
        pid = proc.pid
        time.sleep(0.2)  # Let process start

        # Verify it exists
        result = db.execute(f"SELECT * FROM processes WHERE pid = {pid}")
        assert len(result) == 1

        # Kill via SQL DELETE
        db.execute(f"DELETE FROM processes WHERE pid = {pid}")

        # Wait a bit
        time.sleep(0.5)

        # Verify it's gone
        result = db.execute(f"SELECT * FROM processes WHERE pid = {pid}")
        assert len(result) == 0

    def test_file_table_exists(self, db):
        """Test that files table is queryable"""
        # Note: File table scans limited directories by default
        result = db.execute("SELECT COUNT(*) as count FROM files")
        assert isinstance(result, list)
        # May or may not have files depending on system

    def test_connections_table(self, db):
        """Test network connections table"""
        result = db.execute("SELECT * FROM connections LIMIT 10")
        assert isinstance(result, list)

        # If we have connections, verify columns
        if len(result) > 0:
            expected_columns = {
                'fd', 'family', 'type', 'local_addr', 'local_port',
                'remote_addr', 'remote_port', 'status', 'pid'
            }
            assert set(result[0].keys()) == expected_columns

    def test_system_table(self, db):
        """Test system metrics table"""
        result = db.execute("SELECT * FROM system")
        assert len(result) > 0

        # Verify we have some expected metrics
        metrics = {row['metric'] for row in result}
        expected_metrics = {'cpu_count', 'memory_total', 'platform', 'hostname'}

        assert expected_metrics.issubset(metrics)

    def test_system_specific_metric(self, db):
        """Test querying specific system metric"""
        result = db.execute("SELECT value FROM system WHERE metric = 'cpu_count'")
        assert len(result) == 1
        assert int(result[0]['value']) > 0

    def test_disks_table(self, db):
        """Test disk partitions table"""
        result = db.execute("SELECT * FROM disks")
        assert len(result) > 0  # Should have at least root partition

        # Verify columns
        for disk in result:
            assert 'mountpoint' in disk
            assert 'total_bytes' in disk
            assert disk['total_bytes'] > 0

    def test_users_table(self, db):
        """Test logged-in users table"""
        result = db.execute("SELECT * FROM users")
        # May or may not have users, but should not error
        assert isinstance(result, list)

    def test_memory_hogs_view(self, db):
        """Test memory_hogs view"""
        result = db.execute("SELECT * FROM memory_hogs")
        assert len(result) <= 10  # Should be limited to 10

        # Verify sorting (descending memory)
        if len(result) > 1:
            for i in range(len(result) - 1):
                assert result[i]['memory_bytes'] >= result[i + 1]['memory_bytes']

    def test_cpu_hogs_view(self, db):
        """Test cpu_hogs view"""
        result = db.execute("SELECT * FROM cpu_hogs")
        assert len(result) <= 10

        # All should have positive CPU
        for proc in result:
            assert proc['cpu_percent'] > 0

    def test_listening_ports_view(self, db):
        """Test listening_ports view"""
        result = db.execute("SELECT * FROM listening_ports")
        # May or may not have listening ports
        assert isinstance(result, list)

        # If we have results, verify they're all LISTEN
        for conn in result:
            assert conn['status'] == 'LISTEN'

    def test_format_bytes_function(self, db):
        """Test custom format_bytes function"""
        result = db.execute("SELECT format_bytes(1048576) as formatted")
        assert len(result) == 1
        assert 'MB' in result[0]['formatted']

        result = db.execute("SELECT format_bytes(1024) as formatted")
        assert 'KB' in result[0]['formatted']

    def test_now_function(self, db):
        """Test custom now function"""
        result = db.execute("SELECT now() as timestamp")
        assert len(result) == 1

        timestamp = float(result[0]['timestamp'])
        # Should be close to current time
        assert abs(timestamp - time.time()) < 1

    def test_proc_like_function(self, db):
        """Test custom proc_like function"""
        # Find Python processes (should include our test process)
        result = db.execute(
            "SELECT * FROM processes WHERE proc_like(name, 'python.*')"
        )

        # Should find at least our test process
        assert len(result) > 0

    def test_format_time_function(self, db):
        """Test format_time function"""
        result = db.execute("SELECT format_time(1609459200) as formatted")
        # 1609459200 is 2021-01-01 00:00:00
        assert '2021' in result[0]['formatted']

    def test_complex_query(self, db):
        """Test complex query with joins and filters"""
        sql = """
        SELECT p.pid, p.name, p.memory_bytes
        FROM processes p
        WHERE p.memory_bytes > 1000000
        ORDER BY p.memory_bytes DESC
        LIMIT 5
        """
        result = db.execute(sql)

        # Verify results
        assert len(result) <= 5
        if len(result) > 1:
            for i in range(len(result) - 1):
                assert result[i]['memory_bytes'] >= result[i + 1]['memory_bytes']

    def test_aggregation_query(self, db):
        """Test aggregation functions"""
        result = db.execute("SELECT SUM(memory_bytes) as total FROM processes")
        assert len(result) == 1
        assert result[0]['total'] > 0

    def test_error_handling(self, db):
        """Test error handling for invalid SQL"""
        result = db.execute("SELECT * FROM nonexistent_table")
        assert isinstance(result, dict)
        assert 'error' in result

    def test_invalid_delete(self, db):
        """Test deleting non-existent process"""
        # Try to delete process with very high PID (unlikely to exist)
        result = db.execute("DELETE FROM processes WHERE pid = 999999")
        # Should return error or status
        assert isinstance(result, dict)


def test_standalone_execution():
    """Test that system_db.py can run standalone"""
    # This would be tested by actually running the script
    # For now, just verify we can import it
    from system_db import SystemDatabase
    db = SystemDatabase()
    assert db is not None


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
