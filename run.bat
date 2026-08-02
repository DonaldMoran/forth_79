@echo off
REM Forth-79 runner for Windows

set SCRIPT_DIR=%~dp0
cd /d "%SCRIPT_DIR%"

if not exist "venv" (
    echo Creating virtual environment...
    python -m venv venv
    call venv\Scripts\activate.bat
    echo Installing dependencies (this may take a moment)...
    pip install -r requirements.txt >nul 2>&1
) else (
    call venv\Scripts\activate.bat
)

if not exist "data\blocks.fb" (
    echo Creating block file...
    python src\mkblocks.py
)

echo Starting fig-FORTH 79...
echo Type 'bye' to exit
echo.
python src\main.py
