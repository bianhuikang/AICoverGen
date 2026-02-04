import sys
import os
import queue
import time
import random

from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QPushButton, QLabel, QProgressBar, QFileDialog, QScrollArea,
    QFrame
)
from PyQt6.QtCore import Qt, QThread, pyqtSignal, QTimer, QObject, QUrl
from PyQt6.QtGui import QDragEnterEvent, QDropEvent, QFont
from PyQt6.QtMultimedia import QMediaPlayer, QAudioOutput

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(BASE_DIR, 'src'))

MOCK_MODE = False
try:
    from split_vocals import main_func
except ImportError as e:
    print(f"警告: 无法导入split_vocals模块 ({e})，使用Mock模式")
    MOCK_MODE = True
    
    def mock_main_func(audio_path, progress_callback=None):
        if progress_callback:
            for i in range(1, 101):
                time.sleep(0.05)
                progress_callback(i, f"模拟处理中... {i}%")
        return audio_path, audio_path
    
    main_func = mock_main_func


class WorkerSignals(QObject):
    progress = pyqtSignal(str, int, str)
    finished = pyqtSignal(str, str, str)
    error = pyqtSignal(str)


class SeparatorWorker(QThread):
    def __init__(self, audio_path, task_id):
        super().__init__()
        self.audio_path = audio_path
        self.task_id = task_id
        self.signals = WorkerSignals()
        self._is_running = True
    
    def run(self):
        try:
            def progress_callback(percent, message):
                if self._is_running:
                    self.signals.progress.emit(self.task_id, percent, message)
            
            self.signals.progress.emit(self.task_id, 10, "正在分离人声和伴奏...")
            
            vocals_path, instrumentals_path = main_func(
                self.audio_path,
                progress_callback
            )
            
            if self._is_running:
                self.signals.finished.emit(
                    self.task_id, 
                    vocals_path, 
                    instrumentals_path
                )
        except Exception as e:
            self.signals.error.emit(f"{self.task_id}: {str(e)}")
    
    def stop(self):
        self._is_running = False


class AudioPlayer:
    def __init__(self):
        self.media_player = QMediaPlayer()
        self.audio_output = QAudioOutput()
        self.media_player.setAudioOutput(self.audio_output)
        self.current_file = None
    
    def play(self, audio_path):
        try:
            if self.media_player.playbackState() == QMediaPlayer.PlaybackState.PlayingState:
                self.stop()
            
            self.media_player.setSource(QUrl.fromLocalFile(audio_path))
            self.media_player.play()
            self.current_file = audio_path
            return True
        except Exception as e:
            print(f"播放错误: {e}")
            return False
    
    def stop(self):
        self.media_player.stop()
        self.current_file = None
    
    def is_playing(self):
        return self.media_player.playbackState() == QMediaPlayer.PlaybackState.PlayingState
    
    def get_current_file(self):
        return self.current_file


class TaskWidget(QFrame):
    def __init__(self, filename, task_id, parent=None):
        super().__init__(parent)
        self.filename = filename
        self.task_id = task_id
        self.vocals_path = None
        self.instrumentals_path = None
        self.player = AudioPlayer()
        
        self.setFrameShape(QFrame.Shape.StyledPanel)
        self.setFrameShadow(QFrame.Shadow.Raised)
        self.setStyleSheet("""
            TaskWidget {
                background-color: #f0f0f0;
                border-radius: 8px;
                padding: 10px;
                margin: 5px;
            }
        """)
        
        layout = QVBoxLayout(self)
        
        self.filename_label = QLabel(f"文件: {os.path.basename(filename)}")
        self.filename_label.setFont(QFont("Arial", 10, QFont.Weight.Bold))
        layout.addWidget(self.filename_label)
        
        self.status_label = QLabel("等待处理...")
        self.status_label.setFont(QFont("Arial", 9))
        layout.addWidget(self.status_label)
        
        self.progress_bar = QProgressBar()
        self.progress_bar.setMinimum(0)
        self.progress_bar.setMaximum(100)
        self.progress_bar.setValue(0)
        self.progress_bar.setTextVisible(True)
        layout.addWidget(self.progress_bar)
        
        self.button_layout = QHBoxLayout()
        
        self.play_vocals_btn = QPushButton("播放人声")
        self.play_vocals_btn.setEnabled(False)
        self.play_vocals_btn.clicked.connect(self.play_vocals)
        self.play_vocals_btn.setStyleSheet("""
            QPushButton {
                background-color: #4CAF50;
                color: white;
                border: none;
                padding: 8px 16px;
                border-radius: 4px;
            }
            QPushButton:hover {
                background-color: #45a049;
            }
            QPushButton:disabled {
                background-color: #cccccc;
            }
        """)
        self.button_layout.addWidget(self.play_vocals_btn)
        
        self.play_inst_btn = QPushButton("播放伴奏")
        self.play_inst_btn.setEnabled(False)
        self.play_inst_btn.clicked.connect(self.play_instrumentals)
        self.play_inst_btn.setStyleSheet("""
            QPushButton {
                background-color: #2196F3;
                color: white;
                border: none;
                padding: 8px 16px;
                border-radius: 4px;
            }
            QPushButton:hover {
                background-color: #0b7dda;
            }
            QPushButton:disabled {
                background-color: #cccccc;
            }
        """)
        self.button_layout.addWidget(self.play_inst_btn)
        
        self.stop_btn = QPushButton("停止")
        self.stop_btn.setEnabled(False)
        self.stop_btn.clicked.connect(self.stop_audio)
        self.stop_btn.setStyleSheet("""
            QPushButton {
                background-color: #f44336;
                color: white;
                border: none;
                padding: 8px 16px;
                border-radius: 4px;
            }
            QPushButton:hover {
                background-color: #da190b;
            }
            QPushButton:disabled {
                background-color: #cccccc;
            }
        """)
        self.button_layout.addWidget(self.stop_btn)
        
        layout.addLayout(self.button_layout)
        self.setLayout(layout)
    
    def update_progress(self, percent, message):
        self.progress_bar.setValue(percent)
        self.status_label.setText(message)
    
    def set_finished(self, vocals_path, instrumentals_path):
        self.vocals_path = vocals_path
        self.instrumentals_path = instrumentals_path
        self.progress_bar.setValue(100)
        self.status_label.setText("转换完成!")
        self.play_vocals_btn.setEnabled(True)
        self.play_inst_btn.setEnabled(True)
        self.stop_btn.setEnabled(True)
    
    def set_error(self, error_msg):
        self.status_label.setText(f"错误: {error_msg}")
        self.progress_bar.setStyleSheet("QProgressBar {color: red;}")
    
    def play_vocals(self):
        if self.vocals_path:
            self.player.play(self.vocals_path)
            self.status_label.setText("正在播放人声...")
    
    def play_instrumentals(self):
        if self.instrumentals_path:
            self.player.play(self.instrumentals_path)
            self.status_label.setText("正在播放伴奏...")
    
    def stop_audio(self):
        self.player.stop()
        self.status_label.setText("已停止")


class DragDropWidget(QWidget):
    files_dropped = pyqtSignal(list)
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAcceptDrops(True)
        
        layout = QVBoxLayout(self)
        
        self.label = QLabel("拖动音频文件到这里\n或点击下方按钮选择文件")
        self.label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.label.setFont(QFont("Arial", 14))
        self.label.setStyleSheet("""
            QLabel {
                color: #666;
                padding: 40px;
                border: 2px dashed #aaa;
                border-radius: 10px;
            }
        """)
        layout.addWidget(self.label)
        
        self.select_btn = QPushButton("选择音频文件")
        self.select_btn.setFont(QFont("Arial", 12))
        self.select_btn.setStyleSheet("""
            QPushButton {
                background-color: #2196F3;
                color: white;
                border: none;
                padding: 12px 24px;
                border-radius: 6px;
            }
            QPushButton:hover {
                background-color: #0b7dda;
            }
        """)
        self.select_btn.clicked.connect(self.select_files)
        layout.addWidget(self.select_btn, alignment=Qt.AlignmentFlag.AlignCenter)
        
        layout.addStretch()
        self.setLayout(layout)
    
    def dragEnterEvent(self, event: QDragEnterEvent):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
    
    def dropEvent(self, event: QDropEvent):
        files = []
        for url in event.mimeData().urls():
            if url.isLocalFile():
                path = url.toLocalFile()
                if path.lower().endswith(('.mp3', '.wav', '.flac', '.m4a', '.ogg')):
                    files.append(path)
        
        if files:
            self.files_dropped.emit(files)
    
    def select_files(self):
        files, _ = QFileDialog.getOpenFileNames(
            self,
            "选择音频文件",
            "",
            "音频文件 (*.mp3 *.wav *.flac *.m4a *.ogg);;所有文件 (*)"
        )
        if files:
            self.files_dropped.emit(files)


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("AI音频分离工具")
        self.setGeometry(100, 100, 800, 600)
        
        self.tasks = {}
        self.workers = {}
        self.task_counter = 0
        self.max_threads = 2
        self.task_queue = queue.Queue()
        
        main_widget = QWidget()
        self.setCentralWidget(main_widget)
        main_layout = QVBoxLayout(main_widget)
        
        self.drag_drop_widget = DragDropWidget()
        self.drag_drop_widget.files_dropped.connect(self.add_files)
        main_layout.addWidget(self.drag_drop_widget)
        
        self.scroll_area = QScrollArea()
        self.scroll_area.setWidgetResizable(True)
        self.scroll_content = QWidget()
        self.tasks_layout = QVBoxLayout(self.scroll_content)
        self.tasks_layout.addStretch()
        self.scroll_area.setWidget(self.scroll_content)
        main_layout.addWidget(self.scroll_area)
        
        self.status_bar = self.statusBar()
        self.status_bar.showMessage("就绪 - 拖拽或选择音频文件开始处理")
        
        self.thread_timer = QTimer()
        self.thread_timer.timeout.connect(self.process_queue)
        self.thread_timer.start(100)
    
    def add_files(self, files):
        for file_path in files:
            self.task_counter += 1
            task_id = f"task_{self.task_counter}"
            
            task_widget = TaskWidget(file_path, task_id)
            self.tasks_layout.insertWidget(self.tasks_layout.count() - 1, task_widget)
            
            self.tasks[task_id] = {
                'widget': task_widget,
                'path': file_path,
                'status': 'queued'
            }
            
            self.task_queue.put(task_id)
        
        self.status_bar.showMessage(f"已添加 {len(files)} 个文件到队列")
    
    def process_queue(self):
        active_workers = sum(1 for t in self.tasks.values() if t['status'] == 'processing')
        
        while active_workers < self.max_threads and not self.task_queue.empty():
            task_id = self.task_queue.get()
            if task_id in self.tasks and self.tasks[task_id]['status'] == 'queued':
                self.start_task(task_id)
                active_workers += 1
    
    def start_task(self, task_id):
        task_info = self.tasks[task_id]
        task_info['status'] = 'processing'
        
        worker = SeparatorWorker(task_info['path'], task_id)
        worker.signals.progress.connect(self.on_progress)
        worker.signals.finished.connect(self.on_finished)
        worker.signals.error.connect(self.on_error)
        
        self.workers[task_id] = worker
        worker.start()
        
        task_info['widget'].update_progress(0, "正在初始化...")
        self.status_bar.showMessage(f"正在处理: {os.path.basename(task_info['path'])}")
    
    def on_progress(self, task_id, percent, message):
        if task_id in self.tasks:
            self.tasks[task_id]['widget'].update_progress(percent, message)
    
    def on_finished(self, task_id, vocals_path, instrumentals_path):
        if task_id in self.tasks:
            self.tasks[task_id]['status'] = 'finished'
            self.tasks[task_id]['widget'].set_finished(vocals_path, instrumentals_path)
            
            if task_id in self.workers:
                self.workers[task_id].quit()
                del self.workers[task_id]
            
            self.update_status()
    
    def on_error(self, error_msg):
        task_id = error_msg.split(':')[0]
        if task_id in self.tasks:
            self.tasks[task_id]['status'] = 'error'
            self.tasks[task_id]['widget'].set_error(error_msg)
            
            if task_id in self.workers:
                self.workers[task_id].quit()
                del self.workers[task_id]
            
            self.update_status()
    
    def update_status(self):
        finished = sum(1 for t in self.tasks.values() if t['status'] == 'finished')
        total = len(self.tasks)
        self.status_bar.showMessage(f"完成: {finished}/{total} 个文件")
    
    def closeEvent(self, event):
        for worker in self.workers.values():
            worker.stop()
            worker.wait()
        event.accept()


def main():
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == '__main__':
    main()
