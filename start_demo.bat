@echo off
chcp 65001 >nul
title ContractCraft — 黑客松演示

echo ╔══════════════════════════════════════════╗
echo ║       ContractCraft — 演示启动            ║
echo ║    库帕思黑客松 2026 | 数据集团            ║
echo ╚══════════════════════════════════════════╝
echo.

:: ===== Step 1: Check Python =====
where python >nul 2>&1
if %errorlevel% neq 0 (
    echo [ERROR] 未找到 Python，请先安装 Python 3.10+
    pause
    exit /b 1
)
echo [OK] Python:
python --version

:: ===== Step 2: Install Dependencies =====
echo.
echo [正在安装后端依赖...]
cd /d "%~dp0backend"
pip install -q -r requirements.txt 2>&1 | findstr /V "^$"
echo [OK] 依赖安装完成

:: ===== Step 3: Start Backend =====
echo.
echo [正在启动后端 API (port 8080)...]
start "ContractCraft-Backend" /B python -m uvicorn main:app --host 0.0.0.0 --port 8080 --log-level info

:: Wait for backend to be ready
echo [等待后端就绪...]
:waitloop
timeout /t 2 /nobreak >nul
curl -s http://localhost:8080/health >nul 2>&1
if errorlevel 1 goto waitloop

echo [OK] 后端已就绪 — http://localhost:8080
echo.

:: ===== Step 4: Open Frontend =====
echo [打开前端页面...]
start "" "%~dp0frontend\index.html"

echo.
echo ╔══════════════════════════════════════════╗
echo ║  演示已启动！                              ║
echo ║                                          ║
echo ║  前端页面：本目录 frontend/index.html     ║
echo ║  API 地址：http://localhost:8080          ║
echo ║  API 文档：http://localhost:8080/docs     ║
echo ║                                          ║
echo ║  如需离线演示，在浏览器控制台输入：       ║
echo ║  DEMO_MODE = true                        ║
echo ║  即可切换为纯前端 Mock 模式               ║
echo ╚══════════════════════════════════════════╝
echo.
echo 按任意键停止后端服务器...
pause >nul

:: ===== Step 5: Cleanup =====
echo [正在停止后端...]
taskkill /f /fi "WINDOWTITLE eq ContractCraft-Backend" >nul 2>&1
echo [OK] 后端已停止
pause
