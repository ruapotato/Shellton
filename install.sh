#!/bin/bash
# Installation script for Shellton

set -e  # Exit on error

echo "Installing Shellton - Natural Language Shell via SQL..."
echo

# Check Python version
python_version=$(python3 --version 2>&1 | awk '{print $2}')
echo "Detected Python version: $python_version"

# Verify Python 3.10+
if ! python3 -c 'import sys; assert sys.version_info >= (3, 10)' 2>/dev/null; then
    echo "ERROR: Python 3.10 or higher is required"
    exit 1
fi

# Create virtual environment if it doesn't exist
if [ ! -d "venv" ]; then
    echo "Creating virtual environment..."
    python3 -m venv venv
fi

# Activate virtual environment
echo "Activating virtual environment..."
source venv/bin/activate

# Upgrade pip
echo "Upgrading pip..."
pip install --upgrade pip

# Install dependencies
echo "Installing dependencies..."
pip install -r requirements.txt

# Test installation
echo
echo "Testing installation..."
python3 -c "
import apsw
import psutil
print('✓ APSW version:', apsw.apswversion())
print('✓ psutil version:', psutil.__version__)
print('✓ All core dependencies installed successfully!')
"

echo
echo "Installation complete!"
echo
echo "To get started:"
echo "  1. Activate the virtual environment: source venv/bin/activate"
echo "  2. Run the system database: python3 system_db.py"
echo "  3. Run tests: pytest tests/"
echo
echo "Phase 1 (Virtual SQL Database) is now ready!"
echo "See start.md for next steps (Phase 2: Synthetic Dataset Generation)"
