"""
人声分离 GUI 启动脚本
自动检测环境、安装依赖并启动应用
"""
import os
import sys
import subprocess
import platform


def check_python_version():
    """检查 Python 版本"""
    version = sys.version_info
    print(f"当前 Python 版本: {version.major}.{version.minor}.{version.micro}")
    return version


def check_cuda_available():
    """检查 CUDA 是否可用"""
    try:
        import torch
        return torch.cuda.is_available()
    except ImportError:
        return False


def install_dependencies():
    """安装依赖"""
    print("\n" + "="*50)
    print("正在安装依赖...")
    print("="*50)

    requirements_file = os.path.join(os.path.dirname(os.path.abspath(__file__)), "requirements.txt")

    # 先安装 onnxruntime
    print("\n[1/3] 安装 onnxruntime...")
    if check_cuda_available():
        print("检测到 CUDA，安装 onnxruntime-gpu...")
        subprocess.check_call([sys.executable, "-m", "pip", "install", "onnxruntime-gpu", "-i", "https://pypi.tuna.tsinghua.edu.cn/simple"])
    else:
        print("未检测到 CUDA，安装 onnxruntime (CPU 版本)...")
        subprocess.check_call([sys.executable, "-m", "pip", "install", "onnxruntime", "-i", "https://pypi.tuna.tsinghua.edu.cn/simple"])

    # 安装 PyQt6
    print("\n[2/3] 安装 PyQt6...")
    subprocess.check_call([sys.executable, "-m", "pip", "install", "PyQt6", "PyQt6-Qt6", "-i", "https://pypi.tuna.tsinghua.edu.cn/simple"])

    # 安装其他依赖
    print("\n[3/3] 安装其他依赖...")
    if os.path.exists(requirements_file):
        # 读取 requirements.txt 但排除已安装的包
        with open(requirements_file, 'r') as f:
            lines = f.readlines()

        # 过滤掉 onnxruntime 相关的行，因为已经单独安装了
        filtered_lines = []
        for line in lines:
            line = line.strip()
            if line and not line.startswith('#') and 'onnxruntime' not in line.lower() and 'pyqt6' not in line.lower():
                filtered_lines.append(line)

        # 安装其他依赖
        for package in filtered_lines:
            if package.startswith('--'):
                continue
            try:
                print(f"  安装 {package}...")
                subprocess.check_call([sys.executable, "-m", "pip", "install", package, "-i", "https://pypi.tuna.tsinghua.edu.cn/simple"])
            except subprocess.CalledProcessError as e:
                print(f"  警告: 安装 {package} 失败: {e}")

    print("\n" + "="*50)
    print("依赖安装完成！")
    print("="*50)


def check_dependencies():
    """检查必要的依赖是否已安装"""
    missing = []

    try:
        import onnxruntime
        print(f"✓ onnxruntime 已安装 ({onnxruntime.__version__})")
    except ImportError:
        missing.append("onnxruntime")
        print("✗ onnxruntime 未安装")

    try:
        import PyQt6
        print(f"✓ PyQt6 已安装")
    except ImportError:
        missing.append("PyQt6")
        print("✗ PyQt6 未安装")

    try:
        import torch
        print(f"✓ torch 已安装 ({torch.__version__})")
        if torch.cuda.is_available():
            print(f"  CUDA 可用: {torch.cuda.get_device_name(0)}")
        else:
            print("  CUDA 不可用，将使用 CPU")
    except ImportError:
        missing.append("torch")
        print("✗ torch 未安装")

    try:
        import librosa
        print(f"✓ librosa 已安装")
    except ImportError:
        missing.append("librosa")
        print("✗ librosa 未安装")

    try:
        import soundfile
        print(f"✓ soundfile 已安装")
    except ImportError:
        missing.append("soundfile")
        print("✗ soundfile 未安装")

    try:
        import numpy
        print(f"✓ numpy 已安装 ({numpy.__version__})")
    except ImportError:
        missing.append("numpy")
        print("✗ numpy 未安装")

    return missing


def download_models():
    """下载模型文件"""
    print("\n" + "="*50)
    print("检查模型文件...")
    print("="*50)

    base_dir = os.path.dirname(os.path.abspath(__file__))
    mdxnet_models_dir = os.path.join(base_dir, "mdxnet_models")

    # 检查必要的模型文件
    required_models = [
        "UVR-MDX-NET-Voc_FT.onnx",
        "UVR_MDXNET_KARA_2.onnx",
        "Reverb_HQ_By_FoxJoy.onnx",
        "model_data.json"
    ]

    missing_models = []
    for model in required_models:
        model_path = os.path.join(mdxnet_models_dir, model)
        if os.path.exists(model_path):
            print(f"✓ {model}")
        else:
            print(f"✗ {model} (缺失)")
            missing_models.append(model)

    if missing_models:
        print("\n" + "!"*50)
        print("警告: 以下模型文件缺失:")
        for model in missing_models:
            print(f"  - {model}")
        print("\n请运行以下命令下载模型:")
        print("  python src/download_models.py")
        print("!"*50)
        return False

    return True


def main():
    """主函数"""
    print("="*60)
    print("  人声与伴奏分离工具 - 启动脚本")
    print("="*60)

    # 检查 Python 版本
    version = check_python_version()
    if version.major < 3 or (version.major == 3 and version.minor < 8):
        print("\n错误: 需要 Python 3.8 或更高版本")
        print(f"当前版本: {version.major}.{version.minor}.{version.micro}")
        input("\n按回车键退出...")
        sys.exit(1)

    # 检查依赖
    print("\n" + "="*50)
    print("检查依赖...")
    print("="*50)
    missing = check_dependencies()

    if missing:
        print(f"\n发现 {len(missing)} 个缺失的依赖")
        response = input("是否自动安装缺失的依赖? (y/n): ").strip().lower()
        if response in ('y', 'yes', '是'):
            install_dependencies()
        else:
            print("\n请手动安装依赖后重试:")
            print("  pip install -r requirements.txt")
            input("\n按回车键退出...")
            sys.exit(1)

    # 检查模型文件
    if not download_models():
        response = input("\n模型文件缺失，是否继续启动? (y/n): ").strip().lower()
        if response not in ('y', 'yes', '是'):
            input("\n按回车键退出...")
            sys.exit(1)

    # 启动 GUI
    print("\n" + "="*50)
    print("启动人声分离工具...")
    print("="*50 + "\n")

    try:
        from vocals_separator_gui import main as gui_main
        gui_main()
    except Exception as e:
        print(f"\n启动失败: {e}")
        import traceback
        traceback.print_exc()
        input("\n按回车键退出...")
        sys.exit(1)


if __name__ == "__main__":
    main()
