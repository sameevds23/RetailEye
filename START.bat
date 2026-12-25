

@echo off
title RetailEye - Startup

cd /d "%~dp0"

echo.
echo ========================================
echo          RETAILEYE
echo ========================================
echo.
echo Starting RetailEye...
echo.

if not exist ".venv\Scripts\python.exe" (
    echo ERROR: Project Python environment not found.
    echo Please check the .venv folder.
    pause
    exit /b 1
)

netstat -ano | findstr ":8501" | findstr "LISTENING" >nul
if not errorlevel 1 (
    echo ERROR: Port 8501 is already in use.
    echo Stop the existing RetailEye process first.
    pause
    exit /b 1
)

echo Opening http://localhost:8501
echo.

".venv\Scripts\python.exe" -m streamlit run app.py --server.port 8501

echo.
echo RetailEye has stopped.
pause
