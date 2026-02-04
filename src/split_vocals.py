import os
import json
import hashlib
from mdx import run_mdx

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
mdxnet_models_dir = os.path.join(BASE_DIR, 'mdxnet_models')
output_dir = os.path.join(BASE_DIR, 'song_output')


def get_hash(filepath):
    with open(filepath, 'rb') as f:
        file_hash = hashlib.blake2b()
        while chunk := f.read(8192):
            file_hash.update(chunk)
    return file_hash.hexdigest()[:11]


def main_func(audio_path, progress_callback=None):
    song_id = get_hash(audio_path)
    song_output_dir = os.path.join(output_dir, song_id)
    
    if not os.path.exists(song_output_dir):
        os.makedirs(song_output_dir)
    
    with open(os.path.join(mdxnet_models_dir, 'model_data.json')) as infile:
        mdx_model_params = json.load(infile)
    
    if progress_callback:
        progress_callback(0, "开始分离人声和伴奏...")
    
    vocals_path, instrumentals_path = run_mdx(
        mdx_model_params, 
        song_output_dir, 
        os.path.join(mdxnet_models_dir, 'UVR-MDX-NET-Voc_FT.onnx'), 
        audio_path, 
        denoise=True, 
        keep_orig=True
    )
    
    if progress_callback:
        progress_callback(100, "分离完成")
    
    return vocals_path, instrumentals_path


if __name__ == '__main__':
    import sys
    if len(sys.argv) > 1:
        audio_path = sys.argv[1]
        if os.path.exists(audio_path):
            vocals, inst = main_func(audio_path)
            print(f"人声文件: {vocals}")
            print(f"伴奏文件: {inst}")
        else:
            print(f"文件不存在: {audio_path}")
    else:
        print("用法: python split_vocals.py <音频文件路径>")
