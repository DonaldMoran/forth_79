@echo off
REM Forth-79 runner for Windows

set SCRIPT_DIR=%~dp0
cd /d "%SCRIPT_DIR%"

if not exist "venv" (
    echo Virtual environment not found.
    echo Creating virtual environment...
    python -m venv venv
    call venv\Scripts\activate.bat
    echo Installing dependencies...
    pip install -r requirements.txt
) else (
    call venv\Scripts\activate.bat
)

if not exist "data\blocks.fb" (
    echo Creating block file...
    python src\mkblocks.py
)

python src\main.py %*
