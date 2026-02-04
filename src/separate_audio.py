import json
import os
import shlex
import subprocess
import hashlib

import librosa
import numpy as np
import soundfile as sf
import torch
import torchaudio

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
mdxnet_models_dir = os.path.join(BASE_DIR, 'mdxnet_models')
output_dir = os.path.join(BASE_DIR, 'song_output')

SEPARATION_ENGINE = None

try:
    from mdx import run_mdx, ONNXRUNTIME_AVAILABLE
    if ONNXRUNTIME_AVAILABLE:
        SEPARATION_ENGINE = 'mdx'
except ImportError:
    pass

if SEPARATION_ENGINE is None:
    try:
        import openunmix
        SEPARATION_ENGINE = 'openunmix'
    except ImportError:
        pass


def get_hash(filepath):
    with open(filepath, 'rb') as f:
        file_hash = hashlib.blake2b()
        while chunk := f.read(8192):
            file_hash.update(chunk)
    return file_hash.hexdigest()[:11]


def convert_to_stereo(audio_path):
    wave, sr = librosa.load(audio_path, mono=False, sr=44100)
    if type(wave[0]) != np.ndarray:
        stereo_path = f'{os.path.splitext(audio_path)[0]}_stereo.wav'
        command = shlex.split(f'ffmpeg -y -loglevel error -i "{audio_path}" -ac 2 -f wav "{stereo_path}"')
        subprocess.run(command)
        return stereo_path
    else:
        return audio_path


def separate_audio_mdx(input_audio_path, output_dir):
    with open(os.path.join(mdxnet_models_dir, 'model_data.json')) as infile:
        mdx_model_params = json.load(infile)
    
    stereo_audio_path = convert_to_stereo(input_audio_path)
    
    model_path = os.path.join(mdxnet_models_dir, 'UVR-MDX-NET-Voc_FT.onnx')
    if not os.path.exists(model_path):
        raise FileNotFoundError(
            f"MDX model not found: {model_path}\n"
            "Please download the model and place it in mdxnet_models directory."
        )
    
    vocals_path, instrumentals_path = run_mdx(
        mdx_model_params,
        output_dir,
        model_path,
        stereo_audio_path,
        denoise=True,
        keep_orig=True
    )
    
    return vocals_path, instrumentals_path


def separate_audio_openunmix(input_audio_path, output_dir):
    import openunmix
    import torchaudio
    
    device = 'cuda' if torch.cuda.is_available() else 'cpu'
    
    audio, sr = torchaudio.load(input_audio_path)
    if audio.shape[0] == 1:
        audio = audio.repeat(2, 1)
    
    resampler = torchaudio.transforms.Resample(sr, 44100)
    audio = resampler(audio)
    sr = 44100
    
    audio_tensor = audio.unsqueeze(0).to(device)
    
    separator = openunmix.umxl(device=device)
    
    with torch.no_grad():
        estimates = separator(audio_tensor)
    
    vocals = estimates['vocals'].squeeze(0).cpu()
    accompaniment = estimates['accompaniment'].squeeze(0).cpu()
    
    basename = os.path.splitext(os.path.basename(input_audio_path))[0]
    vocals_path = os.path.join(output_dir, f'{basename}_Vocals.wav')
    instrumentals_path = os.path.join(output_dir, f'{basename}_Instrumental.wav')
    
    torchaudio.save(vocals_path, vocals, sr)
    torchaudio.save(instrumentals_path, accompaniment, sr)
    
    return vocals_path, instrumentals_path


def separate_audio(input_audio_path, output_dir=None):
    """
    Separate vocals and instrumental from a music file.
    
    Args:
        input_audio_path: Path to the input music file (supports mp3, wav, etc.)
        output_dir: Optional output directory. If None, uses default song_output/hash directory
    
    Returns:
        dict: Contains paths to separated files
            - vocals: Path to vocals file
            - instrumental: Path to instrumental file
    """
    if SEPARATION_ENGINE is None:
        raise RuntimeError(
            "No audio separation engine available.\n"
            "Please install one of the following:\n"
            "  - For MDX: pip install onnxruntime-gpu (requires Python <= 3.12)\n"
            "  - For Open-Unmix: pip install openunmix"
        )
    
    if not os.path.exists(input_audio_path):
        raise FileNotFoundError(f"Audio file not found: {input_audio_path}")
    
    song_id = get_hash(input_audio_path)
    
    if output_dir is None:
        output_dir = os.path.join(BASE_DIR, 'song_output', song_id)
    
    if not os.path.exists(output_dir):
        os.makedirs(output_dir)
    
    if SEPARATION_ENGINE == 'mdx':
        vocals_path, instrumentals_path = separate_audio_mdx(input_audio_path, output_dir)
    elif SEPARATION_ENGINE == 'openunmix':
        vocals_path, instrumentals_path = separate_audio_openunmix(input_audio_path, output_dir)
    else:
        raise RuntimeError(f"Unknown separation engine: {SEPARATION_ENGINE}")
    
    return {
        'vocals': vocals_path,
        'instrumental': instrumentals_path
    }


if __name__ == '__main__':
    import sys
    if len(sys.argv) < 2:
        print("Usage: python separate_audio.py <audio_file>")
        sys.exit(1)
    
    audio_path = sys.argv[1]
    result = separate_audio(audio_path)
    print(f"Vocal file: {result['vocals']}")
    print(f"Instrumental file: {result['instrumental']}")
