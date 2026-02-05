"""
人声与伴奏分离工具 - PyQt6 GUI
支持拖拽上传、多线程处理、进度显示和播放功能
"""
import os
import sys
from pathlib import Path
from datetime import datetime

from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QProgressBar, QListWidget, QListWidgetItem,
    QFileDialog, QMessageBox, QStyle, QFrame, QScrollArea, QGridLayout,
    QSizePolicy
)
from PyQt6.QtCore import (
    Qt, QThread, pyqtSignal, QMimeData, QUrl, QSize, QTimer
)
from PyQt6.QtGui import QDragEnterEvent, QDropEvent, QIcon, QFont, QPalette, QColor
from PyQt6.QtMultimedia import QMediaPlayer, QAudioOutput

# 导入人声分离模块
from split_vocals import main_func


class SeparatorWorker(QThread):
    """人声分离工作线程"""
    progress_updated = pyqtSignal(str, int, str)  # file_id, progress, message
    finished_signal = pyqtSignal(str, bool, str, str, str)  # file_id, success, vocals_path, inst_path, error_msg

    def __init__(self, file_id, file_path):
        super().__init__()
        self.file_id = file_id
        self.file_path = file_path
        self._is_running = True

    def progress_callback(self, progress, message):
        """进度回调函数"""
        if self._is_running:
            self.progress_updated.emit(self.file_id, progress, message)

    def run(self):
        """执行分离任务"""
        try:
            self.progress_updated.emit(self.file_id, 0, "等待处理...")

            # 执行人声分离
            vocals_path, instrumentals_path = main_func(
                self.file_path,
                progress_callback=self.progress_callback if self._is_running else None
            )

            if self._is_running:
                self.finished_signal.emit(
                    self.file_id, True, vocals_path, instrumentals_path, ""
                )

        except Exception as e:
            if self._is_running:
                self.finished_signal.emit(self.file_id, False, "", "", str(e))

    def stop(self):
        """停止线程"""
        self._is_running = False
        self.wait(1000)


class FileItemWidget(QFrame):
    """文件项自定义控件"""
    play_vocals_requested = pyqtSignal(str)  # file_path
    play_inst_requested = pyqtSignal(str)  # file_path
    remove_requested = pyqtSignal()  # 移除请求

    def __init__(self, file_id, file_path, parent=None):
        super().__init__(parent)
        self.file_id = file_id
        self.file_path = file_path
        self.vocals_path = None
        self.inst_path = None
        self.status = "pending"  # pending, processing, completed, error

        self.setup_ui()
        self.setStyleSheet(self.get_style_sheet())

    def setup_ui(self):
        """设置UI"""
        self.setFrameShape(QFrame.Shape.StyledPanel)
        self.setMinimumHeight(120)
        self.setMaximumHeight(150)

        layout = QVBoxLayout(self)
        layout.setSpacing(8)
        layout.setContentsMargins(12, 10, 12, 10)

        # 文件信息行
        info_layout = QHBoxLayout()

        # 文件名标签
        file_name = os.path.basename(self.file_path)
        self.name_label = QLabel(f"📁 {file_name}")
        self.name_label.setFont(QFont("Microsoft YaHei", 10, QFont.Weight.Bold))
        self.name_label.setWordWrap(True)
        info_layout.addWidget(self.name_label, stretch=1)

        # 状态标签
        self.status_label = QLabel("⏳ 等待中")
        self.status_label.setFont(QFont("Microsoft YaHei", 9))
        info_layout.addWidget(self.status_label)

        # 移除按钮
        self.remove_btn = QPushButton("✕")
        self.remove_btn.setFixedSize(28, 28)
        self.remove_btn.setToolTip("移除")
        self.remove_btn.clicked.connect(self.remove_requested.emit)
        info_layout.addWidget(self.remove_btn)

        layout.addLayout(info_layout)

        # 进度条
        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.progress_bar.setTextVisible(True)
        self.progress_bar.setFormat("%p% - %v")
        layout.addWidget(self.progress_bar)

        # 消息标签
        self.message_label = QLabel("准备就绪，等待处理...")
        self.message_label.setFont(QFont("Microsoft YaHei", 9))
        self.message_label.setStyleSheet("color: #666;")
        layout.addWidget(self.message_label)

        # 播放控制行（初始隐藏）
        self.play_layout = QHBoxLayout()

        self.play_vocals_btn = QPushButton("🎤 播放人声")
        self.play_vocals_btn.setEnabled(False)
        self.play_vocals_btn.clicked.connect(self.on_play_vocals)
        self.play_layout.addWidget(self.play_vocals_btn)

        self.play_inst_btn = QPushButton("🎵 播放伴奏")
        self.play_inst_btn.setEnabled(False)
        self.play_inst_btn.clicked.connect(self.on_play_inst)
        self.play_layout.addWidget(self.play_inst_btn)

        self.play_layout.addStretch()

        layout.addLayout(self.play_layout)

    def get_style_sheet(self):
        """获取样式表"""
        return """
            FileItemWidget {
                background-color: #f8f9fa;
                border: 2px solid #e9ecef;
                border-radius: 10px;
                margin: 4px;
            }
            FileItemWidget:hover {
                border-color: #adb5bd;
                background-color: #f1f3f5;
            }
            QProgressBar {
                border: 1px solid #ced4da;
                border-radius: 5px;
                text-align: center;
                height: 20px;
            }
            QProgressBar::chunk {
                background-color: #339af0;
                border-radius: 4px;
            }
            QPushButton {
                background-color: #339af0;
                color: white;
                border: none;
                border-radius: 5px;
                padding: 6px 12px;
                font-size: 12px;
            }
            QPushButton:hover {
                background-color: #228be6;
            }
            QPushButton:disabled {
                background-color: #ced4da;
                color: #868e96;
            }
            QPushButton#remove_btn {
                background-color: #ff6b6b;
            }
            QPushButton#remove_btn:hover {
                background-color: #fa5252;
            }
        """

    def update_progress(self, progress, message):
        """更新进度"""
        self.progress_bar.setValue(progress)
        self.message_label.setText(message)

        if progress < 100:
            self.status = "processing"
            self.status_label.setText("🔄 处理中")
            self.status_label.setStyleSheet("color: #339af0;")

    def set_completed(self, vocals_path, inst_path):
        """设置完成状态"""
        self.status = "completed"
        self.vocals_path = vocals_path
        self.inst_path = inst_path

        self.progress_bar.setValue(100)
        self.status_label.setText("✅ 完成")
        self.status_label.setStyleSheet("color: #40c057;")
        self.message_label.setText("处理完成！可以播放人声和伴奏")
        self.message_label.setStyleSheet("color: #40c057;")

        self.play_vocals_btn.setEnabled(True)
        self.play_inst_btn.setEnabled(True)

        # 更新进度条颜色
        self.setStyleSheet(self.get_style_sheet().replace(
            "background-color: #339af0;",
            "background-color: #40c057;"
        ))

    def set_error(self, error_msg):
        """设置错误状态"""
        self.status = "error"

        self.status_label.setText("❌ 错误")
        self.status_label.setStyleSheet("color: #ff6b6b;")
        self.message_label.setText(f"错误: {error_msg}")
        self.message_label.setStyleSheet("color: #ff6b6b;")

        # 更新进度条颜色
        self.setStyleSheet(self.get_style_sheet().replace(
            "background-color: #339af0;",
            "background-color: #ff6b6b;"
        ))

    def on_play_vocals(self):
        """播放人声"""
        if self.vocals_path and os.path.exists(self.vocals_path):
            self.play_vocals_requested.emit(self.vocals_path)

    def on_play_inst(self):
        """播放伴奏"""
        if self.inst_path and os.path.exists(self.inst_path):
            self.play_inst_requested.emit(self.inst_path)


class DropArea(QFrame):
    """拖放区域"""
    files_dropped = pyqtSignal(list)  # 文件路径列表

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAcceptDrops(True)
        self.setup_ui()
        self.setStyleSheet(self.get_normal_style())

    def setup_ui(self):
        """设置UI"""
        self.setMinimumHeight(150)
        self.setMaximumHeight(180)
        self.setFrameShape(QFrame.Shape.StyledPanel)

        layout = QVBoxLayout(self)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        # 图标标签
        self.icon_label = QLabel("📂")
        self.icon_label.setFont(QFont("Segoe UI Emoji", 48))
        self.icon_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.icon_label)

        # 提示文本
        self.text_label = QLabel("拖拽音频文件到此处\n或点击选择文件")
        self.text_label.setFont(QFont("Microsoft YaHei", 12))
        self.text_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.text_label.setStyleSheet("color: #666;")
        layout.addWidget(self.text_label)

        # 支持的格式
        self.format_label = QLabel("支持: MP3, WAV, FLAC, M4A, OGG")
        self.format_label.setFont(QFont("Microsoft YaHei", 9))
        self.format_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.format_label.setStyleSheet("color: #999;")
        layout.addWidget(self.format_label)

    def get_normal_style(self):
        """获取正常状态样式"""
        return """
            DropArea {
                background-color: #f8f9fa;
                border: 3px dashed #adb5bd;
                border-radius: 15px;
            }
        """

    def get_drag_style(self):
        """获取拖拽状态样式"""
        return """
            DropArea {
                background-color: #e7f5ff;
                border: 3px dashed #339af0;
                border-radius: 15px;
            }
        """

    def dragEnterEvent(self, event: QDragEnterEvent):
        """拖拽进入事件"""
        if event.mimeData().hasUrls():
            self.setStyleSheet(self.get_drag_style())
            event.acceptProposedAction()

    def dragLeaveEvent(self, event):
        """拖拽离开事件"""
        self.setStyleSheet(self.get_normal_style())

    def dropEvent(self, event: QDropEvent):
        """拖放事件"""
        self.setStyleSheet(self.get_normal_style())

        files = []
        for url in event.mimeData().urls():
            file_path = url.toLocalFile()
            if self.is_audio_file(file_path):
                files.append(file_path)

        if files:
            self.files_dropped.emit(files)

    def is_audio_file(self, file_path):
        """检查是否为音频文件"""
        audio_extensions = {'.mp3', '.wav', '.flac', '.m4a', '.ogg', '.aac', '.wma'}
        ext = os.path.splitext(file_path)[1].lower()
        return ext in audio_extensions

    def mousePressEvent(self, event):
        """鼠标点击事件"""
        if event.button() == Qt.MouseButton.LeftButton:
            self.open_file_dialog()

    def open_file_dialog(self):
        """打开文件选择对话框"""
        files, _ = QFileDialog.getOpenFileNames(
            self,
            "选择音频文件",
            "",
            "音频文件 (*.mp3 *.wav *.flac *.m4a *.ogg *.aac *.wma);;所有文件 (*.*)"
        )
        if files:
            self.files_dropped.emit(files)


class VocalsSeparatorApp(QMainWindow):
    """人声分离工具主窗口"""

    def __init__(self):
        super().__init__()
        self.setWindowTitle("人声与伴奏分离工具")
        self.setMinimumSize(800, 600)
        self.resize(900, 700)

        # 数据存储
        self.file_items = {}  # file_id -> FileItemWidget
        self.workers = {}  # file_id -> SeparatorWorker
        self.file_counter = 0

        # 音频播放器
        self.media_player = QMediaPlayer()
        self.audio_output = QAudioOutput()
        self.media_player.setAudioOutput(self.audio_output)
        self.current_playing_button = None

        self.setup_ui()
        self.apply_styles()

    def setup_ui(self):
        """设置UI"""
        # 中央部件
        central_widget = QWidget()
        self.setCentralWidget(central_widget)

        # 主布局
        main_layout = QVBoxLayout(central_widget)
        main_layout.setSpacing(15)
        main_layout.setContentsMargins(20, 20, 20, 20)

        # 标题
        title_label = QLabel("🎵 人声与伴奏分离工具")
        title_label.setFont(QFont("Microsoft YaHei", 18, QFont.Weight.Bold))
        title_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title_label.setStyleSheet("color: #333; padding: 10px;")
        main_layout.addWidget(title_label)

        # 拖放区域
        self.drop_area = DropArea()
        self.drop_area.files_dropped.connect(self.add_files)
        main_layout.addWidget(self.drop_area)

        # 控制按钮区域
        control_layout = QHBoxLayout()

        self.add_btn = QPushButton("➕ 添加文件")
        self.add_btn.setFont(QFont("Microsoft YaHei", 10))
        self.add_btn.clicked.connect(self.open_file_dialog)
        control_layout.addWidget(self.add_btn)

        self.start_all_btn = QPushButton("▶️ 开始全部")
        self.start_all_btn.setFont(QFont("Microsoft YaHei", 10))
        self.start_all_btn.clicked.connect(self.start_all_processing)
        control_layout.addWidget(self.start_all_btn)

        self.stop_all_btn = QPushButton("⏹️ 停止全部")
        self.stop_all_btn.setFont(QFont("Microsoft YaHei", 10))
        self.stop_all_btn.clicked.connect(self.stop_all_processing)
        control_layout.addWidget(self.stop_all_btn)

        self.clear_btn = QPushButton("🗑️ 清空列表")
        self.clear_btn.setFont(QFont("Microsoft YaHei", 10))
        self.clear_btn.clicked.connect(self.clear_all_files)
        control_layout.addWidget(self.clear_btn)

        control_layout.addStretch()

        # 播放器控制
        self.play_stop_btn = QPushButton("⏸️ 停止播放")
        self.play_stop_btn.setFont(QFont("Microsoft YaHei", 10))
        self.play_stop_btn.setEnabled(False)
        self.play_stop_btn.clicked.connect(self.stop_playback)
        control_layout.addWidget(self.play_stop_btn)

        main_layout.addLayout(control_layout)

        # 文件列表区域（使用滚动区域）
        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        scroll_area.setFrameShape(QFrame.Shape.NoFrame)
        scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

        self.files_container = QWidget()
        self.files_layout = QVBoxLayout(self.files_container)
        self.files_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.files_layout.setSpacing(10)
        self.files_layout.setContentsMargins(0, 0, 0, 0)

        scroll_area.setWidget(self.files_container)
        main_layout.addWidget(scroll_area, stretch=1)

        # 状态栏
        self.status_label = QLabel("就绪 - 请添加音频文件")
        self.status_label.setFont(QFont("Microsoft YaHei", 9))
        self.status_label.setStyleSheet("color: #666; padding: 5px;")
        main_layout.addWidget(self.status_label)

        # 连接播放器信号
        self.media_player.playbackStateChanged.connect(self.on_playback_state_changed)

    def apply_styles(self):
        """应用样式"""
        self.setStyleSheet("""
            QMainWindow {
                background-color: #ffffff;
            }
            QPushButton {
                background-color: #339af0;
                color: white;
                border: none;
                border-radius: 6px;
                padding: 8px 16px;
                font-size: 13px;
            }
            QPushButton:hover {
                background-color: #228be6;
            }
            QPushButton:pressed {
                background-color: #1c7ed6;
            }
            QPushButton:disabled {
                background-color: #ced4da;
                color: #868e96;
            }
            QScrollArea {
                border: none;
                background-color: transparent;
            }
        """)

    def open_file_dialog(self):
        """打开文件选择对话框"""
        files, _ = QFileDialog.getOpenFileNames(
            self,
            "选择音频文件",
            "",
            "音频文件 (*.mp3 *.wav *.flac *.m4a *.ogg *.aac *.wma);;所有文件 (*.*)"
        )
        if files:
            self.add_files(files)

    def add_files(self, file_paths):
        """添加文件到列表"""
        for file_path in file_paths:
            # 检查文件是否已存在
            for item in self.file_items.values():
                if item.file_path == file_path:
                    continue

            self.file_counter += 1
            file_id = f"file_{self.file_counter}_{datetime.now().strftime('%H%M%S')}"

            # 创建文件项控件
            item_widget = FileItemWidget(file_id, file_path)
            item_widget.play_vocals_requested.connect(self.play_audio)
            item_widget.play_inst_requested.connect(self.play_audio)
            item_widget.remove_requested.connect(lambda fid=file_id: self.remove_file(fid))

            self.file_items[file_id] = item_widget
            self.files_layout.addWidget(item_widget)

        self.update_status()

    def remove_file(self, file_id):
        """移除文件"""
        if file_id in self.file_items:
            # 停止相关的工作线程
            if file_id in self.workers:
                self.workers[file_id].stop()
                del self.workers[file_id]

            # 移除UI控件
            item = self.file_items[file_id]
            self.files_layout.removeWidget(item)
            item.deleteLater()
            del self.file_items[file_id]

            self.update_status()

    def clear_all_files(self):
        """清空所有文件"""
        # 停止所有工作线程
        for worker in self.workers.values():
            worker.stop()
        self.workers.clear()

        # 移除所有UI控件
        for item in self.file_items.values():
            self.files_layout.removeWidget(item)
            item.deleteLater()
        self.file_items.clear()

        self.update_status()

    def start_all_processing(self):
        """开始处理所有文件"""
        for file_id, item in self.file_items.items():
            if item.status == "pending":
                self.start_processing(file_id)

    def start_processing(self, file_id):
        """开始处理单个文件"""
        if file_id not in self.file_items:
            return

        item = self.file_items[file_id]

        # 创建工作线程
        worker = SeparatorWorker(file_id, item.file_path)
        worker.progress_updated.connect(self.on_progress_updated)
        worker.finished_signal.connect(self.on_processing_finished)

        self.workers[file_id] = worker
        worker.start()

        item.update_progress(0, "开始处理...")
        self.update_status()

    def on_progress_updated(self, file_id, progress, message):
        """进度更新回调"""
        if file_id in self.file_items:
            self.file_items[file_id].update_progress(progress, message)

    def on_processing_finished(self, file_id, success, vocals_path, inst_path, error_msg):
        """处理完成回调"""
        if file_id in self.file_items:
            item = self.file_items[file_id]
            if success:
                item.set_completed(vocals_path, inst_path)
            else:
                item.set_error(error_msg)

        # 清理工作线程
        if file_id in self.workers:
            del self.workers[file_id]

        self.update_status()

    def stop_all_processing(self):
        """停止所有处理"""
        for worker in self.workers.values():
            worker.stop()
        self.workers.clear()

        for item in self.file_items.values():
            if item.status == "processing":
                item.status = "pending"
                item.status_label.setText("⏳ 已停止")
                item.status_label.setStyleSheet("color: #ffa94d;")

        self.update_status()

    def play_audio(self, file_path):
        """播放音频"""
        if not os.path.exists(file_path):
            QMessageBox.warning(self, "错误", "音频文件不存在！")
            return

        # 停止当前播放
        self.media_player.stop()

        # 设置新音频
        self.media_player.setSource(QUrl.fromLocalFile(file_path))
        self.audio_output.setVolume(1.0)
        self.media_player.play()

        self.play_stop_btn.setEnabled(True)
        file_name = os.path.basename(file_path)
        self.status_label.setText(f"正在播放: {file_name}")

    def stop_playback(self):
        """停止播放"""
        self.media_player.stop()
        self.play_stop_btn.setEnabled(False)
        self.update_status()

    def on_playback_state_changed(self, state):
        """播放状态改变回调"""
        if state == QMediaPlayer.PlaybackState.StoppedState:
            self.play_stop_btn.setEnabled(False)
            self.update_status()

    def update_status(self):
        """更新状态栏"""
        total = len(self.file_items)
        pending = sum(1 for item in self.file_items.values() if item.status == "pending")
        processing = sum(1 for item in self.file_items.values() if item.status == "processing")
        completed = sum(1 for item in self.file_items.values() if item.status == "completed")
        error = sum(1 for item in self.file_items.values() if item.status == "error")

        status_text = f"总计: {total} | 等待: {pending} | 处理中: {processing} | 完成: {completed} | 错误: {error}"
        self.status_label.setText(status_text)

    def closeEvent(self, event):
        """关闭事件"""
        # 停止所有工作线程
        for worker in self.workers.values():
            worker.stop()

        # 停止播放
        self.media_player.stop()

        event.accept()


def main():
    """主函数"""
    app = QApplication(sys.argv)
    app.setStyle('Fusion')

    # 设置应用字体
    font = QFont("Microsoft YaHei", 10)
    app.setFont(font)

    window = VocalsSeparatorApp()
    window.show()

    sys.exit(app.exec())


if __name__ == '__main__':
    main()
