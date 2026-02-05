import os
import json
import numpy as np
import librosa
import soundfile as sf
from pathlib import Path
import subprocess
import shlex
import sys
from scipy.signal import wiener

# 基础路径
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
MDXNET_MODELS_DIR = os.path.join(BASE_DIR, 'mdxnet_models')
OUTPUT_DIR = os.path.join(BASE_DIR, 'song_output')

# 尝试导入MDX模块
try:
    sys.path.insert(0, os.path.join(BASE_DIR, 'src'))
    from mdx import MDX, MDXModel, run_mdx
    MDX_AVAILABLE = True
except ImportError as e:
    print(f"警告: MDX模块加载失败: {e}")
    print("将使用备用分离方法（效果可能不如MDX）")
    MDX_AVAILABLE = False

# 加载模型参数
MODEL_DATA_PATH = os.path.join(MDXNET_MODELS_DIR, 'model_data.json')
if os.path.exists(MODEL_DATA_PATH):
    with open(MODEL_DATA_PATH, 'r') as f:
        MODEL_PARAMS = json.load(f)
else:
    MODEL_PARAMS = {}

# 默认使用的模型（人声分离模型）
DEFAULT_VOCAL_MODEL = 'UVR-MDX-NET-Voc_FT.onnx'


def convert_to_stereo(audio_path, output_dir=None):
    """
    将音频转换为立体声
    
    Args:
        audio_path: 输入音频文件路径
        output_dir: 输出目录，默认为None（使用原文件目录）
    
    Returns:
        str: 立体声音频文件路径
    """
    wave, sr = librosa.load(audio_path, mono=False, sr=44100)
    
    # 检查是否为单声道
    if type(wave[0]) != np.ndarray:
        if output_dir is None:
            output_dir = os.path.dirname(audio_path)
        stereo_path = os.path.join(output_dir, f'{Path(audio_path).stem}_stereo.wav')
        
        # 使用ffmpeg转换为立体声
        command = shlex.split(f'ffmpeg -y -loglevel error -i "{audio_path}" -ac 2 -f wav "{stereo_path}"')
        subprocess.run(command)
        return stereo_path
    else:
        return audio_path


def apply_soft_mask(magnitude, mask, power=2.0):
    """
    应用软掩码，减少 artifacts
    
    Args:
        magnitude: 频谱幅度
        mask: 二值或软掩码
        power: 掩码功率，越高分离越激进
    
    Returns:
        应用掩码后的幅度
    """
    # 使用软掩码而非硬掩码
    soft_mask = np.power(mask, power)
    return magnitude * soft_mask


def spectral_gate(audio, sr, threshold_db=-40, reduction_db=-20):
    """
    应用频谱门限，减少噪音
    
    Args:
        audio: 输入音频
        sr: 采样率
        threshold_db: 门限阈值 (dB)
        reduction_db: 衰减量 (dB)
    
    Returns:
        处理后的音频
    """
    # 计算 STFT
    D = librosa.stft(audio, n_fft=2048, hop_length=512)
    magnitude = np.abs(D)
    phase = np.angle(D)
    
    # 转换为 dB
    magnitude_db = librosa.amplitude_to_db(magnitude, ref=np.max)
    
    # 应用门限
    mask = magnitude_db > threshold_db
    gain = np.where(mask, 1.0, 10 ** (reduction_db / 20))
    
    # 应用增益
    magnitude_processed = magnitude * gain
    
    # 重建音频
    D_processed = magnitude_processed * np.exp(1j * phase)
    audio_processed = librosa.istft(D_processed, hop_length=512)
    
    return audio_processed


def reduce_noise(audio, sr, noise_reduction_db=10):
    """
    使用维纳滤波减少噪音
    
    Args:
        audio: 输入音频
        sr: 采样率
        noise_reduction_db: 降噪强度
    
    Returns:
        降噪后的音频
    """
    # 估计噪音谱（使用音频的前 0.5 秒作为噪音样本）
    noise_sample_duration = min(int(0.5 * sr), len(audio) // 10)
    noise_sample = audio[:noise_sample_duration]
    
    # 计算噪音的 STFT
    D_noise = librosa.stft(noise_sample, n_fft=2048, hop_length=512)
    noise_power = np.mean(np.abs(D_noise) ** 2, axis=1, keepdims=True)
    
    # 计算完整音频的 STFT
    D = librosa.stft(audio, n_fft=2048, hop_length=512)
    magnitude = np.abs(D)
    phase = np.angle(D)
    signal_power = magnitude ** 2
    
    # 维纳滤波
    wiener_gain = np.maximum(0, (signal_power - noise_reduction_db * noise_power) / (signal_power + 1e-10))
    wiener_gain = np.sqrt(wiener_gain)
    
    # 应用增益
    magnitude_denoised = magnitude * wiener_gain
    
    # 重建音频
    D_denoised = magnitude_denoised * np.exp(1j * phase)
    audio_denoised = librosa.istft(D_denoised, hop_length=512)
    
    return audio_denoised


def hpss_separation(y, sr):
    """
    使用谐波-打击乐分离 (HPSS) 辅助人声分离
    
    Args:
        y: 输入音频
        sr: 采样率
    
    Returns:
        harmonic, percussive: 谐波分量和打击乐分量
    """
    # 计算 STFT
    D = librosa.stft(y, n_fft=2048, hop_length=512)
    
    # HPSS 分离
    D_harmonic, D_percussive = librosa.decompose.hpss(D, margin=16.0)
    
    # 重建时域信号
    y_harmonic = librosa.istft(D_harmonic, hop_length=512)
    y_percussive = librosa.istft(D_percussive, hop_length=512)
    
    return y_harmonic, y_percussive


def separate_vocals_simple(input_audio_path, output_dir=None):
    """
    优化的音频分离方法
    使用多种技术提高分离质量
    
    Args:
        input_audio_path: 输入音频文件路径
        output_dir: 输出目录
    
    Returns:
        dict: 包含输出文件路径的字典
    """
    if output_dir is None:
        output_dir = OUTPUT_DIR
    os.makedirs(output_dir, exist_ok=True)
    
    print("[+] 使用优化方法进行人声伴奏分离...")
    
    # 加载音频
    y, sr = librosa.load(input_audio_path, sr=44100, mono=False)
    
    # 如果是单声道，复制为立体声
    if y.ndim == 1:
        y = np.stack([y, y])
    
    # 分别处理左右声道
    y_left = y[0]
    y_right = y[1]
    
    # 步骤 1: HPSS 分离（人声主要是谐波，鼓点是打击乐）
    y_left_harmonic, y_left_percussive = hpss_separation(y_left, sr)
    y_right_harmonic, y_right_percussive = hpss_separation(y_right, sr)
    
    # 步骤 2: 对谐波分量进行中值滤波分离
    def separate_harmonic(y_harmonic, sr):
        D = librosa.stft(y_harmonic, n_fft=4096, hop_length=1024)  # 更大的 FFT 获得更好的频率分辨率
        magnitude = np.abs(D)
        phase = np.angle(D)
        
        # 使用中值滤波估计伴奏（在时间和频率维度都进行）
        # 频率维度中值滤波
        bg_mag_freq = np.median(magnitude, axis=0, keepdims=True)
        bg_mag_freq = np.repeat(bg_mag_freq, magnitude.shape[0], axis=0)
        
        # 时间维度中值滤波
        bg_mag_time = np.median(magnitude, axis=1, keepdims=True)
        bg_mag_time = np.repeat(bg_mag_time, magnitude.shape[1], axis=1)
        
        # 结合两种估计
        bg_mag = (bg_mag_freq + bg_mag_time) / 2
        
        # 计算软掩码（使用 sigmoid 函数实现平滑过渡）
        ratio = magnitude / (bg_mag + 1e-10)
        mask_vocal = 1 / (1 + np.exp(-5 * (ratio - 1.5)))  # Sigmoid 函数
        mask_bg = 1 - mask_vocal
        
        # 应用软掩码
        vocal_mag = apply_soft_mask(magnitude, mask_vocal, power=1.5)
        bg_mag_final = apply_soft_mask(magnitude, mask_bg, power=1.2)
        
        # 重建音频
        D_vocal = vocal_mag * np.exp(1j * phase)
        D_bg = bg_mag_final * np.exp(1j * phase)
        
        y_vocal = librosa.istft(D_vocal, hop_length=1024)
        y_bg = librosa.istft(D_bg, hop_length=1024)
        
        return y_vocal, y_bg
    
    y_vocal_left, y_bg_left = separate_harmonic(y_left_harmonic, sr)
    y_vocal_right, y_bg_right = separate_harmonic(y_right_harmonic, sr)
    
    # 步骤 3: 合并左右声道
    y_vocal = np.stack([y_vocal_left, y_vocal_right])
    y_bg = np.stack([y_bg_left + y_left_percussive, y_bg_right + y_right_percussive])
    
    # 步骤 4: 后处理 - 降噪
    print("[+] 对人声进行降噪处理...")
    y_vocal_mono = librosa.to_mono(y_vocal)
    y_vocal_denoised = reduce_noise(y_vocal_mono, sr, noise_reduction_db=8)
    y_vocal = np.stack([y_vocal_denoised, y_vocal_denoised])
    
    # 步骤 5: 对伴奏进行门限处理，减少人声残留
    print("[+] 对伴奏进行门限处理...")
    y_bg_mono = librosa.to_mono(y_bg)
    y_bg_gated = spectral_gate(y_bg_mono, sr, threshold_db=-50, reduction_db=-30)
    y_bg = np.stack([y_bg_gated, y_bg_gated])
    
    # 步骤 6: 归一化
    y_vocal = y_vocal / (np.max(np.abs(y_vocal)) + 1e-10) * 0.95
    y_bg = y_bg / (np.max(np.abs(y_bg)) + 1e-10) * 0.95
    
    # 生成输出文件名
    base_name = Path(input_audio_path).stem
    vocals_path = os.path.join(output_dir, f"{base_name}_Vocals.wav")
    instrumental_path = os.path.join(output_dir, f"{base_name}_Instrumental.wav")
    
    # 保存文件
    sf.write(vocals_path, y_vocal.T, sr)
    sf.write(instrumental_path, y_bg.T, sr)
    
    print(f"[+] 人声文件: {vocals_path}")
    print(f"[+] 伴奏文件: {instrumental_path}")
    
    return {
        'vocals': vocals_path,
        'instrumental': instrumental_path
    }


def separate_vocals_instrumental(input_audio_path, output_dir=None, model_name=None):
    """
    分离歌曲中的人声和伴奏
    
    Args:
        input_audio_path: 输入音频文件路径
        output_dir: 输出目录，默认为None（使用song_output目录）
        model_name: 使用的模型文件名，默认为None（使用默认模型）
    
    Returns:
        dict: 包含输出文件路径的字典
            {
                'vocals': 人声文件路径,
                'instrumental': 伴奏文件路径
            }
    """
    # 设置输出目录
    if output_dir is None:
        output_dir = OUTPUT_DIR
    
    # 确保输出目录存在
    os.makedirs(output_dir, exist_ok=True)
    
    # 如果MDX不可用，使用优化方法
    if not MDX_AVAILABLE:
        return separate_vocals_simple(input_audio_path, output_dir)
    
    # 设置模型路径
    if model_name is None:
        model_name = DEFAULT_VOCAL_MODEL
    model_path = os.path.join(MDXNET_MODELS_DIR, model_name)
    
    if not os.path.exists(model_path):
        print(f"警告: 模型文件不存在: {model_path}")
        print("使用优化分离方法...")
        return separate_vocals_simple(input_audio_path, output_dir)
    
    # 转换为立体声
    stereo_path = convert_to_stereo(input_audio_path, output_dir)
    
    # 运行人声分离
    print(f"[+] 正在使用MDX模型分离人声和伴奏...")
    try:
        vocals_path, instrumental_path = run_mdx(
            MODEL_PARAMS,
            output_dir,
            model_path,
            stereo_path,
            denoise=True,
            keep_orig=True
        )
        
        print(f"[+] 人声文件: {vocals_path}")
        print(f"[+] 伴奏文件: {instrumental_path}")
        
        # 清理临时文件
        if stereo_path != input_audio_path and os.path.exists(stereo_path):
            os.remove(stereo_path)
        
        return {
            'vocals': vocals_path,
            'instrumental': instrumental_path
        }
    except Exception as e:
        print(f"MDX分离失败: {e}")
        print("回退到优化方法...")
        if stereo_path != input_audio_path and os.path.exists(stereo_path):
            os.remove(stereo_path)
        return separate_vocals_simple(input_audio_path, output_dir)


def separate_audio(input_audio_path, output_dir=None):
    """
    简化的音频分离接口函数
    
    Args:
        input_audio_path: 输入音频文件路径
        output_dir: 输出目录，默认为None
    
    Returns:
        tuple: (人声文件路径, 伴奏文件路径)
    """
    result = separate_vocals_instrumental(input_audio_path, output_dir)
    return result['vocals'], result['instrumental']


if __name__ == '__main__':
    # 测试示例
    import argparse
    
    parser = argparse.ArgumentParser(description='人声和伴奏分离工具')
    parser.add_argument('input', help='输入音频文件路径')
    parser.add_argument('-o', '--output', help='输出目录', default=None)
    
    args = parser.parse_args()
    
    if not os.path.exists(args.input):
        print(f"错误: 文件不存在 {args.input}")
        sys.exit(1)
    
    result = separate_vocals_instrumental(args.input, args.output)
    print("\n分离完成!")
    print(f"人声: {result['vocals']}")
    print(f"伴奏: {result['instrumental']}")
