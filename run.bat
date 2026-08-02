@echo off
setlocal enabledelayedexpansion

set "SCRIPT_DIR=%~dp0"
cd /d "%SCRIPT_DIR%"

if not exist "venv" goto CREATE_VENV
goto ACTIVATE_VENV

:CREATE_VENV
echo Creating virtual environment...
python -m venv venv
call venv\Scripts\activate.bat
echo Installing dependencies (this may take a moment)...
pip install -r requirements.txt >nul 2>&1
goto CHECK_BLOCKS

:ACTIVATE_VENV
call venv\Scripts\activate.bat

:CHECK_BLOCKS
if not exist "data\blocks.fb" goto MAKE_BLOCKS
goto START_FORTH

:MAKE_BLOCKS
echo Creating block file...
python src\mkblocks.py

:START_FORTH
echo Starting fig-FORTH 79...
echo Type 'bye' to exit
echo.
python src\main.py
