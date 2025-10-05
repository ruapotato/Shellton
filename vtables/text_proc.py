"""
Text Processing Virtual Table - grep/sed/awk equivalents via SQL
"""
import re
import os
import apsw


class TextProcessingVTable:
    """Virtual table for text processing operations"""

    def Create(self, db, modulename, dbname, tablename, *args):
        schema = """
        CREATE TABLE text_processing (
            input TEXT,
            operation TEXT,
            pattern TEXT,
            replacement TEXT,
            flags TEXT,
            output TEXT
        )
        """
        return schema, TextProcessingTable()

    Connect = Create


class TextProcessingTable:
    """Text processing table implementation"""

    def __init__(self):
        # Cache processed results
        self.results = {}
        self.result_id = 0

    def BestIndex(self, constraints, orderbys):
        """Query planner"""
        return None

    def Open(self):
        """Open cursor"""
        return TextProcessingCursor(self)

    def UpdateInsertRow(self, rowid, fields):
        """Process text (INSERT)"""
        input_data = fields[0] if len(fields) > 0 else None
        operation = fields[1] if len(fields) > 1 else 'grep'
        pattern = fields[2] if len(fields) > 2 else None
        replacement = fields[3] if len(fields) > 3 else None
        flags = fields[4] if len(fields) > 4 else None

        if not input_data:
            raise ValueError("Input is required")

        # Check if input is a file path
        if os.path.isfile(input_data):
            with open(input_data, 'r') as f:
                text = f.read()
        else:
            text = input_data

        # Parse flags
        regex_flags = 0
        if flags:
            if 'i' in flags.lower():  # case-insensitive
                regex_flags |= re.IGNORECASE
            if 'm' in flags.lower():  # multiline
                regex_flags |= re.MULTILINE
            if 's' in flags.lower():  # dotall
                regex_flags |= re.DOTALL

        output = ""

        try:
            if operation == 'grep':
                # Filter lines matching pattern
                if not pattern:
                    raise ValueError("Pattern is required for grep")

                lines = text.split('\n')
                matching_lines = []

                for line in lines:
                    if re.search(pattern, line, regex_flags):
                        matching_lines.append(line)

                output = '\n'.join(matching_lines)

            elif operation == 'sed':
                # Search and replace
                if not pattern:
                    raise ValueError("Pattern is required for sed")

                if replacement is None:
                    replacement = ""

                output = re.sub(pattern, replacement, text, flags=regex_flags)

            elif operation == 'awk':
                # Field extraction (simplified awk)
                # Pattern should be field number (e.g., "1" for first field)
                if not pattern:
                    raise ValueError("Field number required for awk")

                try:
                    field_num = int(pattern)
                    lines = text.split('\n')
                    result_lines = []

                    for line in lines:
                        fields = line.split()
                        if 0 < field_num <= len(fields):
                            result_lines.append(fields[field_num - 1])

                    output = '\n'.join(result_lines)
                except ValueError:
                    raise ValueError("Pattern must be a field number for awk operation")

            elif operation == 'cut':
                # Extract columns
                # Pattern should be like "1-3" or "1,3,5"
                if not pattern:
                    raise ValueError("Field spec required for cut")

                lines = text.split('\n')
                result_lines = []

                for line in lines:
                    fields = line.split()
                    selected = []

                    # Parse field spec
                    if '-' in pattern:
                        # Range: e.g., "1-3"
                        start, end = pattern.split('-')
                        start = int(start) - 1
                        end = int(end)
                        selected = fields[start:end]
                    elif ',' in pattern:
                        # List: e.g., "1,3,5"
                        indices = [int(x) - 1 for x in pattern.split(',')]
                        selected = [fields[i] for i in indices if i < len(fields)]
                    else:
                        # Single field
                        idx = int(pattern) - 1
                        if idx < len(fields):
                            selected = [fields[idx]]

                    result_lines.append(' '.join(selected))

                output = '\n'.join(result_lines)

            elif operation == 'sort':
                # Sort lines
                lines = text.split('\n')
                if 'r' in (flags or '').lower():  # reverse
                    lines.sort(reverse=True)
                else:
                    lines.sort()
                output = '\n'.join(lines)

            elif operation == 'uniq':
                # Remove duplicate consecutive lines
                lines = text.split('\n')
                unique_lines = []
                prev = None

                for line in lines:
                    if line != prev:
                        unique_lines.append(line)
                        prev = line

                output = '\n'.join(unique_lines)

            elif operation == 'head':
                # Get first N lines
                n = int(pattern) if pattern else 10
                lines = text.split('\n')
                output = '\n'.join(lines[:n])

            elif operation == 'tail':
                # Get last N lines
                n = int(pattern) if pattern else 10
                lines = text.split('\n')
                output = '\n'.join(lines[-n:])

            elif operation == 'wc':
                # Word count
                lines = text.split('\n')
                words = text.split()
                chars = len(text)

                output = f"Lines: {len(lines)}, Words: {len(words)}, Chars: {chars}"

            else:
                raise ValueError(f"Unknown operation: {operation}")

            # Store result
            self.result_id += 1
            self.results[self.result_id] = {
                'input': input_data,
                'operation': operation,
                'pattern': pattern,
                'replacement': replacement,
                'flags': flags,
                'output': output
            }

            return self.result_id

        except Exception as e:
            # Store error
            self.result_id += 1
            self.results[self.result_id] = {
                'input': input_data,
                'operation': operation,
                'pattern': pattern,
                'replacement': replacement,
                'flags': flags,
                'output': f"ERROR: {str(e)}"
            }
            return self.result_id

    def Disconnect(self):
        """Cleanup"""
        pass

    Destroy = Disconnect


class TextProcessingCursor:
    """Cursor for text processing results"""

    def __init__(self, table):
        self.table = table
        self.result_ids = []
        self.row = 0

    def Filter(self, indexnum, indexstr, constraintargs):
        """Filter results"""
        # Show all results
        self.result_ids = list(self.table.results.keys())
        self.row = 0

    def Eof(self):
        """Check if cursor exhausted"""
        return self.row >= len(self.result_ids)

    def Rowid(self):
        """Return rowid"""
        return self.row

    def Column(self, col):
        """Return column value"""
        if self.row >= len(self.result_ids):
            return None

        result_id = self.result_ids[self.row]
        result = self.table.results[result_id]

        if col == 0:  # input
            return result.get('input')
        elif col == 1:  # operation
            return result.get('operation')
        elif col == 2:  # pattern
            return result.get('pattern')
        elif col == 3:  # replacement
            return result.get('replacement')
        elif col == 4:  # flags
            return result.get('flags')
        elif col == 5:  # output
            return result.get('output')

        return None

    def Next(self):
        """Move to next row"""
        self.row += 1

    def Close(self):
        """Close cursor"""
        pass
