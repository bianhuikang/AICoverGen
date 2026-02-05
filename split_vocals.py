"""
人声与伴奏分离模块
封装了 MDX 模型的调用，提供简单的 main_func 接口
"""
import os
import sys
import json
import hashlib

# 添加 src 目录到路径
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
src_dir = os.path.join(BASE_DIR, 'src')
if src_dir not in sys.path:
    sys.path.insert(0, src_dir)

from mdx import run_mdx

# 模型路径
mdxnet_models_dir = os.path.join(BASE_DIR, 'mdxnet_models')
output_dir = os.path.join(BASE_DIR, 'song_output')


def get_hash(filepath):
    """计算文件哈希值"""
    with open(filepath, 'rb') as f:
        file_hash = hashlib.blake2b()
        while chunk := f.read(8192):
            file_hash.update(chunk)
    return file_hash.hexdigest()[:11]


def main_func(audio_path: str, progress_callback=None) -> tuple:
    """
    人声与伴奏分离主函数

    Args:
        audio_path: 输入音频文件路径
        progress_callback: 进度回调函数，接收 (progress, message) 参数
                          progress 范围 0-100

    Returns:
        tuple: (vocals_path, instrumentals_path)
            - vocals_path: 人声文件路径
            - instrumentals_path: 伴奏文件路径
    """
    if not os.path.exists(audio_path):
        raise FileNotFoundError(f"音频文件不存在: {audio_path}")

    # 获取文件哈希作为输出目录名
    file_hash = get_hash(audio_path)
    song_output_dir = os.path.join(output_dir, file_hash)

    # 创建输出目录
    os.makedirs(song_output_dir, exist_ok=True)

    # 加载模型参数
    model_data_path = os.path.join(mdxnet_models_dir, 'model_data.json')
    with open(model_data_path, 'r') as f:
        mdx_model_params = json.load(f)

    # 第一步：分离人声和伴奏
    if progress_callback:
        progress_callback(10, "正在加载模型...")

    model_path = os.path.join(mdxnet_models_dir, 'UVR-MDX-NET-Voc_FT.onnx')

    if progress_callback:
        progress_callback(30, "正在分离人声与伴奏...")

    vocals_path, instrumentals_path = run_mdx(
        mdx_model_params,
        song_output_dir,
        model_path,
        audio_path,
        denoise=True,
        keep_orig=True
    )

    if progress_callback:
        progress_callback(100, "处理完成！")

    return vocals_path, instrumentals_path


if __name__ == '__main__':
    # 测试代码
    import time

    def test_progress(progress, message):
        print(f"[{progress}%] {message}")

    # 测试文件路径（请替换为实际路径）
    test_audio = "test.mp3"

    if os.path.exists(test_audio):
        print(f"开始处理: {test_audio}")
        start_time = time.time()
        vocals, instrumentals = main_func(test_audio, test_progress)
        print(f"处理完成！耗时: {time.time() - start_time:.2f}秒")
        print(f"人声文件: {vocals}")
        print(f"伴奏文件: {instrumentals}")
    else:
        print(f"测试文件不存在: {test_audio}")
