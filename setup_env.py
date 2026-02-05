"""
环境设置脚本
自动切换 pyenv 到合适的 Python 版本并安装依赖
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


def get_pyenv_versions():
    """获取已安装的 pyenv 版本"""
    result = run_command("pyenv versions", check=False)
    versions = []
    for line in result.stdout.split('\n'):
        line = line.strip()
        if line and not line.startswith('*'):
            versions.append(line.strip('* ').split()[0])
    return versions


def install_python(version):
    """安装指定版本的 Python"""
    print(f"\n正在安装 Python {version}...")
    run_command(f"pyenv install {version}")


def setup_venv(python_version):
    """设置虚拟环境"""
    base_dir = os.path.dirname(os.path.abspath(__file__))
    venv_dir = os.path.join(base_dir, ".venv")

    # 如果虚拟环境已存在，删除它
    if os.path.exists(venv_dir):
        print(f"\n删除旧的虚拟环境...")
        shutil.rmtree(venv_dir)

    # 获取 pyenv 的 Python 路径
    pyenv_python = f"C:\\Users\\1\\.pyenv\\pyenv-win\\versions\\{python_version}\\python.exe"

    if not os.path.exists(pyenv_python):
        print(f"错误: 找不到 Python {python_version}")
        return None

    # 创建虚拟环境
    print(f"\n创建虚拟环境...")
    run_command(f"\"{pyenv_python}\" -m venv \"{venv_dir}\"")

    return venv_dir


def install_packages(venv_dir):
    """安装依赖包"""
    pip_exe = os.path.join(venv_dir, "Scripts", "pip.exe")
    python_exe = os.path.join(venv_dir, "Scripts", "python.exe")

    print("\n升级 pip...")
    run_command(f"\"{python_exe}\" -m pip install --upgrade pip")

    print("\n安装 onnxruntime...")
    run_command(f"\"{pip_exe}\" install onnxruntime -i https://pypi.tuna.tsinghua.edu.cn/simple")

    print("\n安装 PyQt6...")
    run_command(f"\"{pip_exe}\" install PyQt6 PyQt6-Qt6 -i https://pypi.tuna.tsinghua.edu.cn/simple")

    print("\n安装 torch (CUDA 11.8 版本)...")
    run_command(f"\"{pip_exe}\" install torch==2.0.1+cu118 torchaudio==2.0.2+cu118 --extra-index-url https://download.pytorch.org/whl/cu118 -i https://pypi.tuna.tsinghua.edu.cn/simple")

    print("\n安装其他依赖...")
    base_dir = os.path.dirname(os.path.abspath(__file__))
    requirements_file = os.path.join(base_dir, "requirements.txt")

    if os.path.exists(requirements_file):
        with open(requirements_file, 'r') as f:
            lines = f.readlines()

        # 过滤掉已安装的包
        skip_packages = ['onnxruntime', 'pyqt6', 'torch', 'torchaudio']
        for line in lines:
            line = line.strip()
            if not line or line.startswith('#') or line.startswith('--'):
                continue

            package_name = line.split('==')[0].split('>=')[0].lower()
            if any(skip in package_name for skip in skip_packages):
                continue

            try:
                print(f"  安装 {line}...")
                run_command(f"\"{pip_exe}\" install {line} -i https://pypi.tuna.tsinghua.edu.cn/simple", check=False)
            except Exception as e:
                print(f"  警告: 安装 {line} 失败: {e}")


def create_launcher(venv_dir):
    """创建启动器脚本"""
    base_dir = os.path.dirname(os.path.abspath(__file__))
    python_exe = os.path.join(venv_dir, "Scripts", "python.exe")

    launcher_content = f'''@echo off
chcp 65001 >nul
echo ========================================
echo  人声与伴奏分离工具
echo ========================================
echo.
cd /d "{base_dir}"
"{python_exe}" vocals_separator_gui.py
pause
'''

    launcher_path = os.path.join(base_dir, "启动人声分离工具.bat")
    with open(launcher_path, 'w', encoding='utf-8') as f:
        f.write(launcher_content)

    print(f"\n启动器已创建: {launcher_path}")


def main():
    print("="*60)
    print("  环境设置脚本")
    print("="*60)

    # 检查 pyenv
    print("\n检查 pyenv...")
    result = run_command("pyenv --version", check=False)
    if result.returncode != 0:
        print("错误: 未找到 pyenv，请先安装 pyenv-win")
        print("安装指南: https://github.com/pyenv-win/pyenv-win")
        input("\n按回车键退出...")
        return

    # 选择合适的 Python 版本
    target_version = "3.10.11"

    print(f"\n目标 Python 版本: {target_version}")

    # 检查是否已安装
    versions = get_pyenv_versions()
    if target_version not in versions:
        print(f"Python {target_version} 未安装，开始安装...")
        install_python(target_version)
    else:
        print(f"Python {target_version} 已安装")

    # 设置全局版本
    print(f"\n设置 Python {target_version} 为全局版本...")
    run_command(f"pyenv global {target_version}")

    # 设置虚拟环境
    venv_dir = setup_venv(target_version)
    if not venv_dir:
        input("\n按回车键退出...")
        return

    # 安装依赖
    print("\n安装依赖包...")
    try:
        install_packages(venv_dir)
    except Exception as e:
        print(f"安装依赖时出错: {e}")
        print("尝试继续...")

    # 创建启动器
    create_launcher(venv_dir)

    print("\n" + "="*60)
    print("  设置完成！")
    print("="*60)
    print(f"\n虚拟环境位置: {venv_dir}")
    print("\n你可以通过以下方式启动应用:")
    print("1. 双击运行: 启动人声分离工具.bat")
    print("2. 或者运行: .venv\\Scripts\\python.exe vocals_separator_gui.py")

    # 询问是否立即启动
    response = input("\n是否立即启动应用? (y/n): ").strip().lower()
    if response in ('y', 'yes', '是'):
        python_exe = os.path.join(venv_dir, "Scripts", "python.exe")
        os.system(f"\"{python_exe}\" vocals_separator_gui.py")


if __name__ == "__main__":
    main()
