@echo off
chcp 65001 >nul
echo ========================================
echo   安装人声分离工具依赖
echo ========================================
echo.

set PYTHON_PATH=C:\Users\1\.pyenv\pyenv-win\versions\3.9.13\python.exe

echo 检查 Python 3.9.13...
if not exist "%PYTHON_PATH%" (
    echo 错误: 找不到 Python 3.9.13
    echo 请先运行: pyenv install 3.9.13
    pause
    exit /b 1
)

echo Python 3.9.13 已找到
echo.
echo 升级 pip...
"%PYTHON_PATH%" -m pip install --upgrade pip -i https://pypi.tuna.tsinghua.edu.cn/simple

echo.
echo 安装基础依赖...
"%PYTHON_PATH%" -m pip install numpy==1.23.5 -i https://pypi.tuna.tsinghua.edu.cn/simple

echo.
echo 安装 onnxruntime...
"%PYTHON_PATH%" -m pip install onnxruntime==1.16.3 -i https://pypi.tuna.tsinghua.edu.cn/simple

echo.
echo 安装 PyQt6...
"%PYTHON_PATH%" -m pip install PyQt6 PyQt6-Qt6 -i https://pypi.tuna.tsinghua.edu.cn/simple

echo.
echo 安装 torch (CUDA 11.8)...
"%PYTHON_PATH%" -m pip install torch==2.0.1+cu118 torchaudio==2.0.2+cu118 --extra-index-url https://download.pytorch.org/whl/cu118 -i https://pypi.tuna.tsinghua.edu.cn/simple

echo.
echo 安装音频处理库...
"%PYTHON_PATH%" -m pip install librosa==0.9.1 soundfile==0.12.1 tqdm -i https://pypi.tuna.tsinghua.edu.cn/simple

echo.
echo ========================================
echo   依赖安装完成！
echo ========================================
pause
