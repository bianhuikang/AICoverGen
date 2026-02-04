import os
import sys
import uuid
from flask import Flask, request, jsonify, send_file
from werkzeug.utils import secure_filename
from werkzeug.exceptions import BadRequest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from separate_audio import separate_audio

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
UPLOAD_FOLDER = os.path.join(BASE_DIR, 'uploads')
OUTPUT_FOLDER = os.path.join(BASE_DIR, 'song_output')

ALLOWED_EXTENSIONS = {'mp3', 'wav', 'flac', 'ogg', 'm4a', 'aac'}

app = Flask(__name__)
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['MAX_CONTENT_LENGTH'] = 50 * 1024 * 1024

os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(OUTPUT_FOLDER, exist_ok=True)


def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS


@app.route('/separate', methods=['POST'])
def separate():
    """
    Separate vocals and instrumental from an audio file.
    
    POST /separate
    Form Data:
        file: Audio file (mp3, wav, flac, etc.)
    
    Returns:
        JSON with:
            status: 'success'
            vocals: Path to vocals file
            instrumental: Path to instrumental file
    """
    if 'file' not in request.files:
        raise BadRequest('No file part')
    
    file = request.files['file']
    if file.filename == '':
        raise BadRequest('No selected file')
    
    if not allowed_file(file.filename):
        raise BadRequest(f'File type not allowed. Allowed types: {ALLOWED_EXTENSIONS}')
    
    try:
        filename = secure_filename(file.filename)
        unique_id = str(uuid.uuid4())[:8]
        basename, ext = os.path.splitext(filename)
        unique_filename = f"{basename}_{unique_id}{ext}"
        filepath = os.path.join(app.config['UPLOAD_FOLDER'], unique_filename)
        file.save(filepath)
        
        result = separate_audio(filepath)
        
        return jsonify({
            'status': 'success',
            'vocals': result['vocals'],
            'instrumental': result['instrumental'],
            'message': 'Audio separated successfully'
        })
    
    except Exception as e:
        return jsonify({
            'status': 'error',
            'message': str(e)
        }), 500


@app.route('/download/<path:filepath>', methods=['GET'])
def download(filepath):
    """
    Download a separated audio file.
    
    GET /download/<filepath>
    
    Args:
        filepath: Path to the file (from separate response)
    
    Returns:
        Audio file
    """
    try:
        if not os.path.exists(filepath):
            return jsonify({'status': 'error', 'message': 'File not found'}), 404
        
        return send_file(filepath, as_attachment=True)
    
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)}), 500


@app.route('/health', methods=['GET'])
def health():
    """Health check endpoint."""
    return jsonify({'status': 'healthy'})


@app.route('/', methods=['GET'])
def index():
    """API documentation."""
    return jsonify({
        'endpoints': {
            '/separate': 'POST - Separate vocals and instrumental from audio file',
            '/download/<filepath>': 'GET - Download separated file',
            '/health': 'GET - Health check'
        },
        'usage': 'POST /separate with form data: file=<audio_file>'
    })


if __name__ == '__main__':
    print("=" * 50)
    print("Audio Separation Server")
    print("=" * 50)
    print(f"Upload folder: {UPLOAD_FOLDER}")
    print(f"Output folder: {OUTPUT_FOLDER}")
    print("\nEndpoints:")
    print("  POST /separate - Separate vocals and instrumental")
    print("  GET /download/<filepath> - Download separated file")
    print("  GET /health - Health check")
    print("\nStarting server on http://localhost:5000")
    print("=" * 50)
    app.run(host='0.0.0.0', port=5000, debug=True)
