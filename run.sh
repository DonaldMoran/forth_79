#!/bin/bash
# Forth-79 runner - activates venv and starts the REPL

# Get the directory where this script is located
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

# Check if venv exists
if [ ! -d "venv" ]; then
    echo "⚠️  Virtual environment not found."
    echo "Creating virtual environment..."
    python3 -m venv venv
    source venv/bin/activate
    echo "Installing dependencies..."
    pip install -r requirements.txt
else
    source venv/bin/activate
fi

# Check if blocks.fb exists, create if not
if [ ! -f "data/blocks.fb" ]; then
    echo "📝 Creating block file..."
    python src/mkblocks.py
fi

# Start the application
python src/main.py "$@"
