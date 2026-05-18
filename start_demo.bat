@echo off
chcp 65001 >nul 2>&1
title ContractCraft Demo

echo ============================================
echo       ContractCraft - Demo Launcher
echo       Kupasi Hackathon 2026
echo ============================================
echo.

:: ===== Step 1: Check Python =====
where python >nul 2>&1
if %errorlevel% neq 0 (
    echo [ERROR] Python not found. Please install Python 3.10+
    pause
    exit /b 1
)
echo [OK] Python:
python --version

:: ===== Step 2: Install Backend Dependencies =====
echo.
echo [INFO] Installing backend dependencies...
cd /d "%~dp0backend"
pip install -q -r requirements.txt
if %errorlevel% neq 0 (
    echo [WARN] pip install failed, but continuing...
)
echo [OK] Dependencies ready

:: ===== Step 3: Start Backend Server =====
echo.
echo [INFO] Starting backend API on port 8080...
start /B "ContractCraft-Backend" python -m uvicorn main:app --host 0.0.0.0 --port 8080 --log-level info > backend.log 2>&1

:: Wait for backend to be ready
echo [INFO] Waiting for backend to be ready...
:waitloop
timeout /t 2 /nobreak >nul
where curl >nul 2>&1
if %errorlevel% equ 0 (
    curl -s --connect-timeout 2 http://localhost:8080/health >nul 2>&1
    if errorlevel 1 goto waitloop
) else (
    :: fallback: just wait 5 seconds if no curl
    echo [INFO] curl not found, waiting 10 seconds...
    timeout /t 10 /nobreak >nul
)
echo [OK] Backend is ready!

:: ===== Step 4: Open Frontend =====
echo [INFO] Opening frontend...
start "" "%~dp0frontend\index.html"

echo.
echo ============================================
echo  Demo Launched Successfully!
echo.
echo  Frontend : %~dp0frontend\index.html
echo  API      : http://localhost:8080
echo  API Docs : http://localhost:8080/docs
echo.
echo  To use offline mock mode, open browser
echo  console and type: DEMO_MODE = true
echo ============================================
echo.
echo Press any key to STOP the backend server...
pause >nul

:: ===== Step 5: Cleanup =====
echo [INFO] Stopping backend...
taskkill /f /fi "WINDOWTITLE eq ContractCraft-Backend" >nul 2>&1
echo [OK] Backend stopped.
pause
