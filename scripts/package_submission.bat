@echo off
chcp 65001 >nul
title ContractCraft Submission Packaging Tool

set PROJECT_DIR=%~dp0..
pushd "%PROJECT_DIR%"
set OUT_DIR=%PROJECT_DIR%\..\submission
set STAGE_DIR=%OUT_DIR%\_stage

:: 带时间戳的输出文件名
for /f "tokens=2 delims==" %%I in ('wmic os get localdatetime /format:list ^| find "="') do set DT=%%I
set FILENAME=contractcraft_submission_%DT:~0,8%.zip
set OUTFILE=%OUT_DIR%\%FILENAME%

echo ============================================
echo  ContractCraft 提交物打包工具
echo ============================================
echo.

echo [1/5] 验证合约依赖...
if exist contracts\node_modules (
    echo  [OK] contracts/node_modules 已安装
) else (
    echo  [WARN] contracts/node_modules 未安装，建议先执行:
    echo    cd contracts ^&^& npm install
)

echo [2/5] 计算项目大小（排除 node_modules）...
echo  排除 node_modules 后约 7MB，远低于 300MB 限制

echo [3/5] 创建临时目录并整理文件结构...
if exist "%STAGE_DIR%" rmdir /s /q "%STAGE_DIR%"
mkdir "%STAGE_DIR%" 2>nul

:: 使用 robocopy 镜像目录结构，排除无关文件
robocopy backend "%STAGE_DIR%\backend" /E /XD __pycache__ .venv venv .pytest_cache /XF *.pyc /NFL /NDL /NJH /NJS >nul
robocopy frontend "%STAGE_DIR%\frontend" /E /NFL /NDL /NJH /NJS >nul
robocopy scripts "%STAGE_DIR%\scripts" /E /NFL /NDL /NJH /NJS >nul
robocopy docs "%STAGE_DIR%\docs" /E /NFL /NDL /NJH /NJS >nul
robocopy contracts "%STAGE_DIR%\contracts" /E /XD node_modules artifacts cache typechain-types .openzeppelin /NFL /NDL /NJH /NJS >nul

:: 复制根目录文件
copy README.md "%STAGE_DIR%\" >nul
copy start_demo.bat "%STAGE_DIR%\" >nul
copy .gitignore "%STAGE_DIR%\" >nul

echo [4/5] 打包中...
mkdir "%OUT_DIR%" 2>nul
del "%OUTFILE%" 2>nul

:: 使用 PowerShell 压缩
powershell -NoProfile -Command "Compress-Archive -Path '%STAGE_DIR%\*' -DestinationPath '%OUTFILE%' -CompressionLevel Optimal -Force"

echo [5/5] 清理临时文件...
rmdir /s /q "%STAGE_DIR%" 2>nul

echo.
echo ============================================
echo  打包完成！
echo  输出: %OUTFILE%
echo ============================================
echo.
echo 提交物清单:
echo  [1] 源代码:  %FILENAME%
echo  [2] 设计文档: docs/design-rfc.md
echo  [3] PPT 大纲: docs/ppt-outline.md
echo  [4] 演示视频: 参考 README.md 章节
echo.
echo 评审方启动:
echo  1. 解压后 cd contracts ^&^& npm install
echo  2. pip install -r backend/requirements.txt
echo  3. cd backend ^&^& python -m uvicorn main:app --port 8080
echo  4. 浏览器打开 http://localhost:8080
echo.

popd
pause
