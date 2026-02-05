"""
使用 conda 设置环境
自动创建 conda 环境并安装依赖
"""
import os
import sys
import subprocess
import shutil


def run_command(cmd, check=True):
    """运行命令"""
    print(f">>> {cmd}")
    result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
    if result.stdout:
        print(result.stdout)
    if result.stderr:
        print(result.stderr)
    if check and result.returncode != 0:
        raise RuntimeError(f"命令失败: {cmd}")
    return result


def check_conda():
    """检查 conda 是否可用"""
    result = run_command("conda --version", check=False)
    return result.returncode == 0


def create_conda_env():
    """创建 conda 环境"""
    env_name = "vocals_separator"

    # 检查环境是否已存在
    result = run_command(f"conda env list | findstr {env_name}", check=False)

    if env_name in result.stdout:
        print(f"环境 {env_name} 已存在，删除旧环境...")
        run_command(f"conda env remove -n {env_name} -y")

    # 创建新环境
    print(f"\n创建 conda 环境 {env_name} (Python 3.10)...")
    run_command(f"conda create -n {env_name} python=3.10 -y")

    return env_name


def install_packages(env_name):
    """安装依赖包"""
    print("\n激活环境并安装依赖...")

    # 使用 conda 安装一些包
    print("\n[1/5] 使用 conda 安装基础包...")
    run_command(f"conda install -n {env_name} numpy librosa soundfile scipy -y -c conda-forge", check=False)

    # 使用 pip 安装其他包
    print("\n[2/5] 安装 onnxruntime...")
    run_command(f"conda run -n {env_name} pip install onnxruntime -i https://pypi.tuna.tsinghua.edu.cn/simple", check=False)

    print("\n[3/5] 安装 PyQt6...")
    run_command(f"conda run -n {env_name} pip install PyQt6 PyQt6-Qt6 -i https://pypi.tuna.tsinghua.edu.cn/simple", check=False)

    print("\n[4/5] 安装 torch (CUDA 11.8 版本)...")
    run_command(f"conda run -n {env_name} pip install torch==2.0.1+cu118 torchaudio==2.0.2+cu118 --extra-index-url https://download.pytorch.org/whl/cu118 -i https://pypi.tuna.tsinghua.edu.cn/simple", check=False)

    print("\n[5/5] 安装其他依赖...")
    base_dir = os.path.dirname(os.path.abspath(__file__))
    requirements_file = os.path.join(base_dir, "requirements.txt")

    if os.path.exists(requirements_file):
        with open(requirements_file, 'r') as f:
            lines = f.readlines()

        # 过滤掉已安装的包
        skip_packages = ['onnxruntime', 'pyqt6', 'torch', 'torchaudio', 'numpy', 'librosa', 'soundfile', 'scipy']
        for line in lines:
            line = line.strip()
            if not line or line.startswith('#') or line.startswith('--'):
                continue

            package_name = line.split('==')[0].split('>=')[0].lower()
            if any(skip in package_name for skip in skip_packages):
                continue

            try:
                print(f"  安装 {line}...")
                run_command(f"conda run -n {env_name} pip install {line} -i https://pypi.tuna.tsinghua.edu.cn/simple", check=False)
            except Exception as e:
                print(f"  警告: 安装 {line} 失败: {e}")


def create_launcher(env_name):
    """创建启动器脚本"""
    base_dir = os.path.dirname(os.path.abspath(__file__))

    # Windows 批处理文件
    launcher_content = f'''@echo off
chcp 65001 >nul
echo ========================================
echo  人声与伴奏分离工具
echo ========================================
echo.
cd /d "{base_dir}"
call conda activate {env_name}
python vocals_separator_gui.py
pause
'''

    launcher_path = os.path.join(base_dir, "启动人声分离工具.bat")
    with open(launcher_path, 'w', encoding='utf-8') as f:
        f.write(launcher_content)

    print(f"\n启动器已创建: {launcher_path}")

    # PowerShell 脚本
    ps_content = f'''# 人声与伴奏分离工具启动脚本
$Host.UI.RawUI.WindowTitle = "人声与伴奏分离工具"
Write-Host "========================================" -ForegroundColor Cyan
Write-Host "  人声与伴奏分离工具" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""

Set-Location "{base_dir}"
conda activate {env_name}
python vocals_separator_gui.py
'''

    ps_path = os.path.join(base_dir, "启动人声分离工具.ps1")
    with open(ps_path, 'w', encoding='utf-8') as f:
        f.write(ps_content)

    print(f"PowerShell 启动器已创建: {ps_path}")


def main():
    print("="*60)
    print("  Conda 环境设置脚本")
    print("="*60)

    # 检查 conda
    print("\n检查 conda...")
    if not check_conda():
        print("错误: 未找到 conda")
        print("请安装 Anaconda 或 Miniconda:")
        print("  - Anaconda: https://www.anaconda.com/download")
        print("  - Miniconda: https://docs.conda.io/en/latest/miniconda.html")
        input("\n按回车键退出...")
        return

    print("conda 已安装")

    # 创建环境
    try:
        env_name = create_conda_env()
    except Exception as e:
        print(f"创建环境失败: {e}")
        print("尝试使用现有环境...")
        env_name = "vocals_separator"

    # 安装依赖
    try:
        install_packages(env_name)
    except Exception as e:
        print(f"安装依赖时出错: {e}")
        print("尝试继续...")

    # 创建启动器
    create_launcher(env_name)

    print("\n" + "="*60)
    print("  设置完成！")
    print("="*60)
    print(f"\nConda 环境名称: {env_name}")
    print("\n你可以通过以下方式启动应用:")
    print("1. 双击运行: 启动人声分离工具.bat")
    print("2. 或者在终端运行:")
    print(f"   conda activate {env_name}")
    print("   python vocals_separator_gui.py")

    # 询问是否立即启动
    response = input("\n是否立即启动应用? (y/n): ").strip().lower()
    if response in ('y', 'yes', '是'):
        os.chdir(os.path.dirname(os.path.abspath(__file__)))
        subprocess.run(f"conda activate {env_name} && python vocals_separator_gui.py", shell=True)


if __name__ == "__main__":
    main()
