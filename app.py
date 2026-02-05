import os
import uuid
import time
import threading
from datetime import datetime
from pathlib import Path

from flask import Flask, request, jsonify, send_file
from werkzeug.utils import secure_filename

from voice_separator import separate_vocals_instrumental

app = Flask(__name__)

# 配置
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
UPLOAD_FOLDER = os.path.join(BASE_DIR, 'uploads')
OUTPUT_FOLDER = os.path.join(BASE_DIR, 'song_output')
ALLOWED_EXTENSIONS = {'wav', 'mp3', 'flac', 'ogg', 'm4a', 'wma'}

# 确保目录存在
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(OUTPUT_FOLDER, exist_ok=True)

# 存储任务状态
tasks = {}
tasks_lock = threading.Lock()


def allowed_file(filename):
    """检查文件扩展名是否允许"""
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS


@app.route('/')
def index():
    """首页 - API文档"""
    return jsonify({
        'name': '人声伴奏分离API',
        'version': '1.0.0',
        'endpoints': {
            'POST /api/separate': '上传音频文件进行人声伴奏分离',
            'GET /api/status/<task_id>': '查询任务状态',
            'GET /api/download/<task_id>/<type>': '下载分离后的文件 (type: vocals 或 instrumental)',
            'GET /api/tasks': '获取所有任务列表'
        }
    })


@app.route('/api/separate', methods=['POST'])
def separate_audio():
    """
    人声伴奏分离接口
    
    请求方式: POST
    Content-Type: multipart/form-data
    
    参数:
        - file: 音频文件 (必需)
    
    返回:
        {
            'success': True/False,
            'task_id': '任务ID',
            'message': '状态信息'
        }
    """
    # 检查是否有文件
    if 'file' not in request.files:
        return jsonify({'success': False, 'error': '没有上传文件'}), 400
    
    file = request.files['file']
    
    # 检查文件名
    if file.filename == '':
        return jsonify({'success': False, 'error': '文件名为空'}), 400
    
    # 检查文件类型
    if not allowed_file(file.filename):
        return jsonify({
            'success': False, 
            'error': f'不支持的文件类型。支持的格式: {", ".join(ALLOWED_EXTENSIONS)}'
        }), 400
    
    # 生成任务ID
    task_id = str(uuid.uuid4())[:8]
    
    # 保存上传的文件
    filename = secure_filename(file.filename)
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    input_filename = f"{timestamp}_{task_id}_{filename}"
    input_path = os.path.join(UPLOAD_FOLDER, input_filename)
    file.save(input_path)
    
    # 创建任务
    with tasks_lock:
        tasks[task_id] = {
            'id': task_id,
            'status': 'processing',
            'created_at': datetime.now().isoformat(),
            'input_file': filename,
            'input_path': input_path,
            'vocals_path': None,
            'instrumental_path': None,
            'error': None
        }
    
    # 在后台线程中处理
    def process_task():
        try:
            print(f"[Task {task_id}] 开始处理: {filename}")
            
            # 执行分离
            result = separate_vocals_instrumental(input_path, OUTPUT_FOLDER)
            
            with tasks_lock:
                tasks[task_id]['status'] = 'completed'
                tasks[task_id]['vocals_path'] = result['vocals']
                tasks[task_id]['instrumental_path'] = result['instrumental']
            
            print(f"[Task {task_id}] 处理完成")
            
        except Exception as e:
            print(f"[Task {task_id}] 处理失败: {str(e)}")
            with tasks_lock:
                tasks[task_id]['status'] = 'failed'
                tasks[task_id]['error'] = str(e)
    
    thread = threading.Thread(target=process_task)
    thread.start()
    
    return jsonify({
        'success': True,
        'task_id': task_id,
        'message': '任务已创建，正在处理中',
        'check_status_url': f'/api/status/{task_id}'
    })


@app.route('/api/status/<task_id>', methods=['GET'])
def get_status(task_id):
    """
    查询任务状态
    
    返回:
        {
            'task_id': '任务ID',
            'status': 'processing/completed/failed',
            'created_at': '创建时间',
            'input_file': '原始文件名',
            'vocals_url': '人声文件下载链接 (完成后)',
            'instrumental_url': '伴奏文件下载链接 (完成后)',
            'error': '错误信息 (失败时)'
        }
    """
    with tasks_lock:
        task = tasks.get(task_id)
    
    if not task:
        return jsonify({'success': False, 'error': '任务不存在'}), 404
    
    response = {
        'task_id': task['id'],
        'status': task['status'],
        'created_at': task['created_at'],
        'input_file': task['input_file']
    }
    
    if task['status'] == 'completed':
        response['vocals_url'] = f'/api/download/{task_id}/vocals'
        response['instrumental_url'] = f'/api/download/{task_id}/instrumental'
    elif task['status'] == 'failed':
        response['error'] = task['error']
    
    return jsonify(response)


@app.route('/api/download/<task_id>/<file_type>', methods=['GET'])
def download_file(task_id, file_type):
    """
    下载分离后的文件
    
    参数:
        - task_id: 任务ID
        - file_type: vocals (人声) 或 instrumental (伴奏)
    """
    if file_type not in ['vocals', 'instrumental']:
        return jsonify({'success': False, 'error': '文件类型错误，只能是 vocals 或 instrumental'}), 400
    
    with tasks_lock:
        task = tasks.get(task_id)
    
    if not task:
        return jsonify({'success': False, 'error': '任务不存在'}), 404
    
    if task['status'] != 'completed':
        return jsonify({'success': False, 'error': f'任务尚未完成，当前状态: {task["status"]}'}), 400
    
    file_path = task['vocals_path'] if file_type == 'vocals' else task['instrumental_path']
    
    if not file_path or not os.path.exists(file_path):
        return jsonify({'success': False, 'error': '文件不存在'}), 404
    
    return send_file(file_path, as_attachment=True)


@app.route('/api/tasks', methods=['GET'])
def list_tasks():
    """获取所有任务列表"""
    with tasks_lock:
        task_list = [
            {
                'task_id': t['id'],
                'status': t['status'],
                'created_at': t['created_at'],
                'input_file': t['input_file']
            }
            for t in tasks.values()
        ]
    
    return jsonify({
        'total': len(task_list),
        'tasks': sorted(task_list, key=lambda x: x['created_at'], reverse=True)
    })


@app.route('/api/cleanup', methods=['POST'])
def cleanup_tasks():
    """清理已完成的任务（可选）"""
    removed = 0
    with tasks_lock:
        completed_tasks = [tid for tid, t in tasks.items() if t['status'] in ['completed', 'failed']]
        for tid in completed_tasks:
            del tasks[tid]
            removed += 1
    
    return jsonify({'success': True, 'removed': removed})


if __name__ == '__main__':
    print("=" * 50)
    print("人声伴奏分离服务器")
    print("=" * 50)
    print(f"上传目录: {UPLOAD_FOLDER}")
    print(f"输出目录: {OUTPUT_FOLDER}")
    print("=" * 50)
    print("API 端点:")
    print("  POST /api/separate       - 上传音频文件进行分离")
    print("  GET  /api/status/<id>    - 查询任务状态")
    print("  GET  /api/download/<id>/<type> - 下载结果文件")
    print("  GET  /api/tasks          - 查看所有任务")
    print("=" * 50)
    print("服务器启动在 http://0.0.0.0:5000")
    print("=" * 50)
    
    app.run(host='0.0.0.0', port=5000, debug=False, threaded=True)
