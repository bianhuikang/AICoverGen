@echo off
chcp 65001 >nul
echo ========================================
echo   人声与伴奏分离工具
echo ========================================
echo.

set PYTHON_PATH=C:\Users\1\.pyenv\pyenv-win\versions\3.9.13\python.exe
set SCRIPT_PATH=%~dp0vocals_separator_gui.py

echo 正在检查 Python 3.9.13...
if not exist "%PYTHON_PATH%" (
    echo 错误: 找不到 Python 3.9.13
    echo 请先运行: pyenv install 3.9.13
    pause
    exit /b 1
)

echo 正在启动应用...
"%PYTHON_PATH%" "%SCRIPT_PATH%"

pause
