
@echo off
title RetailEye - Launching
cd /d "%~dp0"

echo =====================================
echo       RETAILEYE MONITORING SYSTEM
echo =====================================
echo.
echo Starting RetailEye...

if not exist ".venv\Scripts\python.exe" (
    echo Python environment not found!
    pause
    exit /b 1
)

if not exist "app.py" (
    echo app.py not found!
    pause
    exit /b 1
)

start "RetailEye Server" "%~dp0.venv\Scripts\python.exe" -m streamlit run "%~dp0app.py" --server.address 127.0.0.1 --server.port 8501 --server.headless true

timeout /t 8 /nobreak >nul

start "" "http://localhost:8501"

exit
