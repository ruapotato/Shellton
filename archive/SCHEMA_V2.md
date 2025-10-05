# Shellton Schema V2 - Comprehensive Bash Capabilities

## Design Goals
- Support 99.9% of common bash scripting operations
- Everything accessible via SQL queries
- Safe execution with rollback/dry-run capabilities
- Comprehensive error handling

## Existing Tables (Keep)
1. **processes** - Process management (read-only)
2. **files** - File system browsing (read-only)
3. **network** - Network connections (read-only)
4. **system_info** - System information (read-only)
5. **disk** - Disk usage (read-only)
6. **users** - User information (read-only)

## New Tables (Write Capabilities)

### 7. shell_commands - Execute Arbitrary Commands
```sql
CREATE VIRTUAL TABLE shell_commands (
    command TEXT PRIMARY KEY,      -- Command to execute
    stdout TEXT,                   -- Standard output
    stderr TEXT,                   -- Standard error
    exit_code INTEGER,             -- Exit status
    execution_time_ms INTEGER,     -- Execution time
    working_directory TEXT,        -- Working directory
    environment TEXT,              -- JSON of env vars
    timeout_ms INTEGER,            -- Timeout in milliseconds
    dry_run INTEGER DEFAULT 0      -- If 1, don't execute
);

-- Usage examples:
-- SELECT stdout FROM shell_commands WHERE command = 'ls -la';
-- SELECT exit_code, stderr FROM shell_commands WHERE command = 'invalid-cmd';
```

### 8. file_operations - File Read/Write/Modify
```sql
CREATE VIRTUAL TABLE file_operations (
    path TEXT PRIMARY KEY,         -- File path
    operation TEXT,                -- 'read', 'write', 'append', 'delete', 'copy', 'move'
    content TEXT,                  -- File content (read/write)
    destination TEXT,              -- For copy/move operations
    mode TEXT,                     -- File permissions (chmod)
    owner TEXT,                    -- File owner (chown)
    created INTEGER,               -- Created timestamp
    modified INTEGER,              -- Modified timestamp
    size_bytes INTEGER,            -- File size
    exists INTEGER,                -- 0 or 1
    is_directory INTEGER           -- 0 or 1
);

-- Usage examples:
-- Read: SELECT content FROM file_operations WHERE path = '/etc/hosts';
-- Write: INSERT INTO file_operations (path, operation, content) VALUES ('/tmp/test.txt', 'write', 'Hello');
-- Copy: INSERT INTO file_operations (path, operation, destination) VALUES ('/tmp/a.txt', 'copy', '/tmp/b.txt');
-- Delete: INSERT INTO file_operations (path, operation) VALUES ('/tmp/test.txt', 'delete');
```

### 9. environment - Environment Variables
```sql
CREATE VIRTUAL TABLE environment (
    name TEXT PRIMARY KEY,         -- Variable name
    value TEXT,                    -- Variable value
    scope TEXT DEFAULT 'session'   -- 'system', 'user', 'session'
);

-- Usage examples:
-- Read: SELECT value FROM environment WHERE name = 'PATH';
-- Set: INSERT INTO environment (name, value) VALUES ('MY_VAR', 'my_value');
-- Update: UPDATE environment SET value = '/new/path' WHERE name = 'PATH';
-- Delete: DELETE FROM environment WHERE name = 'MY_VAR';
```

### 10. text_processing - grep/sed/awk Equivalents
```sql
CREATE VIRTUAL TABLE text_processing (
    input TEXT,                    -- Input text or file path
    operation TEXT,                -- 'grep', 'sed', 'awk', 'cut', 'sort', 'uniq'
    pattern TEXT,                  -- Regex pattern or field spec
    replacement TEXT,              -- For sed operations
    flags TEXT,                    -- Operation flags (case-insensitive, etc)
    output TEXT                    -- Processed output
);

-- Usage examples:
-- grep: SELECT output FROM text_processing WHERE input = '/var/log/syslog' AND operation = 'grep' AND pattern = 'error';
-- sed: SELECT output FROM text_processing WHERE input = 'hello world' AND operation = 'sed' AND pattern = 'world' AND replacement = 'universe';
```

### 11. archives - Tar/Zip Operations
```sql
CREATE VIRTUAL TABLE archives (
    path TEXT PRIMARY KEY,         -- Archive path
    operation TEXT,                -- 'create', 'extract', 'list'
    format TEXT,                   -- 'tar', 'tar.gz', 'zip', '7z'
    source_path TEXT,              -- Path to archive/extract
    destination TEXT,              -- Extraction destination
    contents TEXT,                 -- JSON list of files (for list operation)
    compression_level INTEGER DEFAULT 6
);

-- Usage examples:
-- Create: INSERT INTO archives (path, operation, format, source_path) VALUES ('/tmp/backup.tar.gz', 'create', 'tar.gz', '/home/user/data');
-- Extract: INSERT INTO archives (path, operation, destination) VALUES ('/tmp/backup.tar.gz', 'extract', '/tmp/restore');
-- List: SELECT contents FROM archives WHERE path = '/tmp/backup.tar.gz' AND operation = 'list';
```

### 12. git_repos - Git Operations
```sql
CREATE VIRTUAL TABLE git_repos (
    path TEXT PRIMARY KEY,         -- Repository path
    operation TEXT,                -- 'clone', 'pull', 'push', 'commit', 'status', 'log', 'branch'
    url TEXT,                      -- Remote URL (for clone)
    branch TEXT,                   -- Branch name
    message TEXT,                  -- Commit message
    author TEXT,                   -- Commit author
    output TEXT,                   -- Operation output/status
    files_changed TEXT             -- JSON list of changed files
);

-- Usage examples:
-- Clone: INSERT INTO git_repos (path, operation, url) VALUES ('/tmp/repo', 'clone', 'https://github.com/user/repo.git');
-- Status: SELECT output FROM git_repos WHERE path = '/tmp/repo' AND operation = 'status';
-- Commit: INSERT INTO git_repos (path, operation, message) VALUES ('/tmp/repo', 'commit', 'feat: add feature');
```

### 13. packages - Package Management
```sql
CREATE VIRTUAL TABLE packages (
    name TEXT PRIMARY KEY,         -- Package name
    operation TEXT,                -- 'install', 'remove', 'update', 'search', 'info'
    version TEXT,                  -- Package version
    installed INTEGER,             -- 0 or 1
    description TEXT,              -- Package description
    manager TEXT                   -- 'apt', 'yum', 'pacman', 'pip', 'npm', etc.
);

-- Usage examples:
-- Install: INSERT INTO packages (name, operation, manager) VALUES ('htop', 'install', 'apt');
-- Search: SELECT name, description FROM packages WHERE operation = 'search' AND name LIKE '%python%' AND manager = 'apt';
-- List installed: SELECT name, version FROM packages WHERE installed = 1 AND manager = 'pip';
```

### 14. services - Systemd/Service Management
```sql
CREATE VIRTUAL TABLE services (
    name TEXT PRIMARY KEY,         -- Service name
    operation TEXT,                -- 'start', 'stop', 'restart', 'enable', 'disable', 'status'
    status TEXT,                   -- 'active', 'inactive', 'failed'
    enabled INTEGER,               -- 0 or 1
    pid INTEGER,                   -- Process ID if running
    uptime_seconds INTEGER,        -- How long running
    memory_bytes INTEGER,          -- Memory usage
    output TEXT                    -- Status output
);

-- Usage examples:
-- Start: INSERT INTO services (name, operation) VALUES ('nginx', 'start');
-- Status: SELECT status, enabled, uptime_seconds FROM services WHERE name = 'nginx';
-- Enable: INSERT INTO services (name, operation) VALUES ('nginx', 'enable');
```

### 15. docker_containers - Docker Management
```sql
CREATE VIRTUAL TABLE docker_containers (
    container_id TEXT PRIMARY KEY, -- Container ID
    name TEXT,                     -- Container name
    operation TEXT,                -- 'run', 'stop', 'start', 'remove', 'exec', 'logs'
    image TEXT,                    -- Docker image
    command TEXT,                  -- Command to run/exec
    status TEXT,                   -- 'running', 'exited', 'paused'
    ports TEXT,                    -- JSON of port mappings
    volumes TEXT,                  -- JSON of volume mounts
    environment TEXT,              -- JSON of env vars
    output TEXT                    -- Command output
);

-- Usage examples:
-- Run: INSERT INTO docker_containers (name, operation, image, ports) VALUES ('web', 'run', 'nginx:latest', '{"80":"8080"}');
-- Stop: INSERT INTO docker_containers (name, operation) VALUES ('web', 'stop');
-- Logs: SELECT output FROM docker_containers WHERE name = 'web' AND operation = 'logs';
```

### 16. cron_jobs - Cron/Scheduled Tasks
```sql
CREATE VIRTUAL TABLE cron_jobs (
    id INTEGER PRIMARY KEY,        -- Job ID
    schedule TEXT,                 -- Cron schedule (5-field format)
    command TEXT,                  -- Command to execute
    user TEXT,                     -- User to run as
    enabled INTEGER DEFAULT 1,     -- 0 or 1
    last_run INTEGER,              -- Last execution timestamp
    next_run INTEGER,              -- Next scheduled run
    output_log TEXT                -- Path to output log
);

-- Usage examples:
-- Add: INSERT INTO cron_jobs (schedule, command) VALUES ('0 2 * * *', '/usr/local/bin/backup.sh');
-- List: SELECT schedule, command, next_run FROM cron_jobs WHERE enabled = 1;
-- Disable: UPDATE cron_jobs SET enabled = 0 WHERE id = 5;
```

### 17. http_requests - HTTP Client
```sql
CREATE VIRTUAL TABLE http_requests (
    url TEXT PRIMARY KEY,          -- Request URL
    method TEXT DEFAULT 'GET',     -- HTTP method
    headers TEXT,                  -- JSON of headers
    body TEXT,                     -- Request body
    response_code INTEGER,         -- HTTP status code
    response_body TEXT,            -- Response body
    response_headers TEXT,         -- JSON of response headers
    timeout_ms INTEGER DEFAULT 30000,
    follow_redirects INTEGER DEFAULT 1
);

-- Usage examples:
-- GET: SELECT response_body FROM http_requests WHERE url = 'https://api.github.com/repos/user/repo';
-- POST: INSERT INTO http_requests (url, method, headers, body) VALUES ('https://api.com/data', 'POST', '{"Content-Type":"application/json"}', '{"key":"value"}');
```

### 18. json_data - Parse/Query JSON
```sql
CREATE VIRTUAL TABLE json_data (
    source TEXT,                   -- JSON string or file path
    query TEXT,                    -- JSONPath or jq expression
    result TEXT,                   -- Query result
    valid INTEGER,                 -- JSON validation status
    error TEXT                     -- Parse error if any
);

-- Usage examples:
-- Parse: SELECT result FROM json_data WHERE source = '{"name":"John","age":30}' AND query = '$.name';
-- From file: SELECT result FROM json_data WHERE source = '/tmp/data.json' AND query = '.users[].email';
```

## Implementation Priority
1. **shell_commands** - Most important, enables everything
2. **file_operations** - Critical for file manipulation
3. **environment** - Needed for shell scripting
4. **text_processing** - Common text operations
5. **archives** - Backup/restore operations
6. **git_repos** - Developer workflows
7. **packages** - Software management
8. **services** - Service management
9. Others as needed

## Safety Features
- All write operations logged
- Dry-run mode for testing
- Transaction support where possible
- Explicit confirmation for dangerous operations
- Sandboxing options
