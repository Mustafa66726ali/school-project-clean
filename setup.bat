@echo off
REM Windows setup script for Madrasaty
REM - Creates a virtual environment
REM - Installs requirements
REM - Applies DB migrations (if configured)
REM - Runs the app

SETLOCAL ENABLEDELAYEDEXPANSION

SET VENV_DIR=.venv

echo [1/4] Creating virtual environment (if not exists)...
IF NOT EXIST "%VENV_DIR%" (
    py -3 -m venv "%VENV_DIR%"
    IF %ERRORLEVEL% NEQ 0 (
        echo Failed to create virtual environment. Ensure Python is installed and added to PATH.
        exit /b 1
    )
)

echo [2/4] Activating virtual environment...
CALL "%VENV_DIR%\Scripts\activate.bat"
IF %ERRORLEVEL% NEQ 0 (
    echo Failed to activate virtual environment.
    exit /b 1
)

python -V
pip -V

echo [3/4] Installing requirements...
pip install --upgrade pip
pip install -r requirements.txt
IF %ERRORLEVEL% NEQ 0 (
    echo Failed to install requirements.
    exit /b 1
)

IF EXIST "alembic.ini" (
    echo [Optional] Applying database migrations...
    REM Uncomment the next line if your DB is configured and reachable
    REM alembic upgrade head
)

echo [4/4] Starting the app...
python run.py

ENDLOCAL
