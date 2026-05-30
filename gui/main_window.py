# -*- coding: utf-8 -*-
"""
主窗口（QMainWindow + 微信风格 QSS）
左侧控制面板 + 右侧视频预览 + 底部日志
"""

import logging
import os
import shutil

import cv2
import numpy as np
from PyQt6.QtCore import Qt, QThreadPool, QUrl
from PyQt6.QtGui import QAction, QShortcut, QKeySequence, QPixmap, QDesktopServices
from PyQt6.QtWidgets import (
    QMainWindow, QSplitter, QFileDialog, QMessageBox,
    QStatusBar, QLabel, QDialog, QVBoxLayout, QHBoxLayout, QApplication,
    QPushButton, QStackedWidget, QWidget
)

import version
from config.settings import ConfigManager
from core.processors import get_processor
from gui.control_panel import ControlPanel
from gui.video_widget import VideoWidget
from gui.log_panel import LogPanel
from gui.settings_dialog import SettingsDialog
from gui.model_manager_page import ModelManagerPage
from gui.report_page import ReportPage
from gui.performance_panel import PerformancePanel
from gui.dataset_page import DatasetPage
from gui.theme import Color, set_scale
from gui.styles import build_stylesheet
from gui.error_dialog import show_error
from workers.file_processor_worker import FileProcessorWorker
from workers.stream_worker import StreamWorker


class MainWindow(QMainWindow):
    """PyQt6 主窗口（微信现代化风格）"""

    def __init__(self):
        super().__init__()
        self.setWindowTitle("智能交通图像增强系统")
        self.resize(1400, 900)

        self.config = ConfigManager()
        self.stream_worker = None
        self.file_worker = None
        self.current_processor = None
        self.is_streaming = False
        self.is_processing = False
        self.last_output = None
        self._file_paused = False
        self._task_queue = []
        self._current_task_index = -1

        self._setup_ui()
        self._setup_menu()
        self._setup_shortcuts()
        self._connect_signals()
        self._load_config()
        self._setup_logging()

    # =====================================================
    # UI 构建
    # =====================================================

    def _setup_ui(self):
        # 创建功能页面
        self.stacked_widget = QStackedWidget()

        # Page 0: 实时检测
        self.detection_page = self._create_detection_page()
        self.stacked_widget.addWidget(self.detection_page)

        # Page 1: 模型库
        self.model_manager_page = ModelManagerPage(self.config)
        self.stacked_widget.addWidget(self.model_manager_page)

        # Page 2: 数据报表
        self.report_page = ReportPage()
        self.stacked_widget.addWidget(self.report_page)

        # Page 3: 数据集工具
        self.dataset_page = DatasetPage()
        self.stacked_widget.addWidget(self.dataset_page)

        # 左侧导航栏
        nav_widget = QWidget()
        nav_widget.setFixedWidth(140)
        nav_widget.setStyleSheet(f"background-color: {Color.BG_CARD}; border-right: 1px solid {Color.BORDER};")
        nav_layout = QVBoxLayout(nav_widget)
        nav_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        nav_layout.setSpacing(2)
        nav_layout.setContentsMargins(0, 16, 0, 16)

        self.nav_btn_detection = QPushButton("实时检测")
        self.nav_btn_detection.setObjectName("nav")
        self.nav_btn_detection.setCheckable(True)
        self.nav_btn_detection.setChecked(True)
        self.nav_btn_detection.clicked.connect(lambda: self._switch_page(0))
        nav_layout.addWidget(self.nav_btn_detection)

        self.nav_btn_models = QPushButton("模型库")
        self.nav_btn_models.setObjectName("nav")
        self.nav_btn_models.setCheckable(True)
        self.nav_btn_models.clicked.connect(lambda: self._switch_page(1))
        nav_layout.addWidget(self.nav_btn_models)

        self.nav_btn_reports = QPushButton("数据报表")
        self.nav_btn_reports.setObjectName("nav")
        self.nav_btn_reports.setCheckable(True)
        self.nav_btn_reports.clicked.connect(lambda: self._switch_page(2))
        nav_layout.addWidget(self.nav_btn_reports)

        self.nav_btn_dataset = QPushButton("数据集")
        self.nav_btn_dataset.setObjectName("nav")
        self.nav_btn_dataset.setCheckable(True)
        self.nav_btn_dataset.clicked.connect(lambda: self._switch_page(3))
        nav_layout.addWidget(self.nav_btn_dataset)

        nav_layout.addStretch()

        # 主布局
        central = QWidget()
        layout = QHBoxLayout(central)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(nav_widget)
        layout.addWidget(self.stacked_widget, 1)
        self.setCentralWidget(central)

        # 状态栏
        self.status_bar = QStatusBar()
        self.setStatusBar(self.status_bar)
        self.status_label = QLabel("就绪")
        self.status_label.setObjectName("statusReady")
        self.status_bar.addWidget(self.status_label)
        self.fps_label = QLabel("FPS: --")
        self.status_bar.addPermanentWidget(self.fps_label)
        self.track_stats_label = QLabel("Active: -- | Lost: -- | IDSW: --")
        self.status_bar.addPermanentWidget(self.track_stats_label)

    def _create_detection_page(self):
        """创建实时检测页面（控制面板 + 视频预览 + 性能监控 + 日志）"""
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(6)

        # 上方：控制面板 + (视频预览 + 性能监控)
        splitter = QSplitter(Qt.Orientation.Horizontal)
        self.control_panel = ControlPanel()

        # 右侧垂直分割：视频预览 + 性能面板
        self.right_splitter = QSplitter(Qt.Orientation.Vertical)
        self.video_widget = VideoWidget()
        self.performance_panel = PerformancePanel()
        self.right_splitter.addWidget(self.video_widget)
        self.right_splitter.addWidget(self.performance_panel)
        self.right_splitter.setStretchFactor(0, 3)
        self.right_splitter.setStretchFactor(1, 1)

        splitter.addWidget(self.control_panel)
        splitter.addWidget(self.right_splitter)
        splitter.setStretchFactor(0, 0)
        splitter.setStretchFactor(1, 1)
        layout.addWidget(splitter, 1)

        # 下方：日志面板
        self.log_panel = LogPanel()
        self.log_panel.setMaximumHeight(150)
        layout.addWidget(self.log_panel)

        return page

    def _switch_page(self, index: int):
        """切换主功能页面"""
        self.stacked_widget.setCurrentIndex(index)

        buttons = [self.nav_btn_detection, self.nav_btn_models,
                   self.nav_btn_reports, self.nav_btn_dataset]
        for idx, btn in enumerate(buttons):
            btn.setChecked(idx == index)

        if index == 1:
            self.model_manager_page.refresh()
        elif index == 2:
            self.report_page.refresh()
        elif index == 3:
            self.dataset_page.refresh()

    def _set_status(self, text: str, level: str = "ready"):
        """更新状态栏文本与颜色 (ready/busy/ok/error)"""
        name_map = {
            "ready": "statusReady",
            "busy": "statusBusy",
            "ok": "statusOk",
            "error": "statusError",
        }
        self.status_label.setText(text)
        self.status_label.setObjectName(name_map.get(level, "statusReady"))
        self.status_label.style().unpolish(self.status_label)
        self.status_label.style().polish(self.status_label)

    def _update_fps_label(self, fps: float = None):
        """根据 fps 阈值更新颜色：>=20 绿，10-20 黄，<10 红"""
        if fps is None:
            self.fps_label.setText("FPS: --")
            self.fps_label.setObjectName("")
        else:
            self.fps_label.setText(f"FPS: {fps:.1f}")
            if fps >= 20:
                self.fps_label.setObjectName("metricGood")
            elif fps >= 10:
                self.fps_label.setObjectName("metricWarn")
            else:
                self.fps_label.setObjectName("metricBad")
        self.fps_label.style().unpolish(self.fps_label)
        self.fps_label.style().polish(self.fps_label)

    def _setup_menu(self):
        menubar = self.menuBar()

        file_menu = menubar.addMenu("文件(&F)")
        open_act = QAction("打开(&O)", self)
        open_act.setShortcut(QKeySequence.StandardKey.Open)
        open_act.triggered.connect(self._on_open_file)
        file_menu.addAction(open_act)

        save_act = QAction("保存结果(&S)", self)
        save_act.setShortcut(QKeySequence.StandardKey.Save)
        save_act.triggered.connect(self._save_result)
        file_menu.addAction(save_act)

        file_menu.addSeparator()
        settings_act = QAction("设置(&P)", self)
        settings_act.triggered.connect(self._open_settings)
        file_menu.addAction(settings_act)

        file_menu.addSeparator()
        exit_act = QAction("退出(&Q)", self)
        exit_act.triggered.connect(self.close)
        file_menu.addAction(exit_act)

        # 帮助菜单
        help_menu = menubar.addMenu("帮助(&H)")
        about_act = QAction("关于(&A)", self)
        about_act.triggered.connect(self._show_about)
        help_menu.addAction(about_act)

    def _setup_shortcuts(self):
        QShortcut(QKeySequence("Space"), self, self._on_toggle_pause)
        QShortcut(QKeySequence("Escape"), self, self._on_escape)

    def _on_escape(self):
        """Escape 键：先退出全屏，再停止流"""
        if self.video_widget.is_fullscreen():
            self.video_widget._toggle_fullscreen()
        else:
            self._stop_stream()
        QShortcut(QKeySequence("F11"), self, self._toggle_video_fullscreen)
        QShortcut(QKeySequence("Shift+S"), self, self._take_screenshot)

    def _toggle_video_fullscreen(self):
        self.video_widget._toggle_fullscreen()

    def _take_screenshot(self):
        self.video_widget.take_screenshot()

    def _connect_signals(self):
        cp = self.control_panel
        cp.file_selected.connect(self._on_file_selected)
        cp.mode_changed.connect(self._on_mode_changed)
        cp.start_processing.connect(self._start_file_processing)
        cp.save_result.connect(self._save_result)
        cp.start_stream.connect(self._start_stream)
        cp.stop_stream.connect(self._stop_stream)
        cp.line_ratio_changed.connect(self.video_widget.set_line_ratio)
        cp.line_ratio_changed.connect(self._on_line_ratio_changed)
        cp.pixels_per_meter_changed.connect(self._on_ppm_changed)
        cp.tracker_changed.connect(self._on_tracker_changed)
        cp.toggle_pause.connect(self._on_toggle_pause)
        cp.model_path_changed.connect(self._on_model_path_changed)
        cp.export_excel.connect(self._on_export_excel)
        cp.export_json.connect(self._on_export_json)
        cp.open_model_manager.connect(lambda: self._switch_page(1))

        self.video_widget.line_changed.connect(cp.set_line_ratio)
        self.video_widget.add_file_clicked.connect(self._on_open_file)
        self.video_widget.open_camera_clicked.connect(lambda: self._start_stream(0))
        self.video_widget.screenshot_taken.connect(self._on_screenshot_taken)
        self.video_widget.fullscreen_toggled.connect(self._on_video_fullscreen)

    # =====================================================
    # 配置加载与持久化
    # =====================================================

    def _load_config(self):
        # 恢复界面缩放
        saved_scale = self.config.get("ui_scale")
        if saved_scale:
            set_scale(float(saved_scale))
            QApplication.instance().setStyleSheet(build_stylesheet())

        geo = self.config.get("window_geometry")
        if geo:
            try:
                self.restoreGeometry(bytes.fromhex(geo))
            except Exception:
                pass

        # 恢复 splitter 状态
        splitter_state = self.config.get("right_splitter_state")
        if splitter_state:
            try:
                self.right_splitter.restoreState(bytes.fromhex(splitter_state))
            except Exception:
                pass

        self.control_panel.set_mode(self.config.get("last_mode", "去雾"))
        self.control_panel.set_url(self.config.get("last_stream_url", ""))
        self.control_panel.set_line_ratio(self.config.get("line_y_ratio", 0.5))
        self.control_panel.set_pixels_per_meter(self.config.get("pixels_per_meter", 15.0))
        self.control_panel.set_tracker(self.config.get("tracker", "bytetrack"))
        self.control_panel.set_model_path(self.config.get("speed_model_path", "yolo11n.pt"))

        self._on_mode_changed(self.control_panel.get_mode())

    def closeEvent(self, event):
        self.config.set("window_geometry", self.saveGeometry().toHex().data().decode())
        self.config.set("right_splitter_state", self.right_splitter.saveState().toHex().data().decode())
        self.config.set("last_mode", self.control_panel.get_mode())
        self.config.set("last_stream_url", self.control_panel.get_url())
        self.config.set("line_y_ratio", self.control_panel.get_line_ratio())
        self.config.set("pixels_per_meter", self.control_panel.get_pixels_per_meter())
        self.config.set("tracker", self.control_panel.get_tracker())
        self.config.set("speed_model_path", self.control_panel.get_model_path())
        self.config.save()

        self._stop_stream()
        if self.file_worker:
            self.file_worker.cancel()
            QThreadPool.globalInstance().waitForDone(3000)

        event.accept()

    # =====================================================
    # 通用事件处理
    # =====================================================

    def _on_open_file(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "选择文件", self.config.get("last_file_path", ""),
            "媒体文件 (*.jpg *.png *.jpeg *.bmp *.mp4 *.avi *.mov *.mkv)"
        )
        if path:
            self.control_panel.set_file_path(path)
            self.config.set("last_file_path", path)
            self._on_file_selected(path)

    def _on_file_selected(self, path):
        self.log_panel.append_info(f"已选择文件: {path}")
        ext = os.path.splitext(path)[1].lower()
        if ext in (".mp4", ".avi", ".mov", ".mkv"):
            cap = cv2.VideoCapture(path)
            ret, frame = cap.read()
            cap.release()
            if ret:
                self.video_widget.set_frame(frame)
        else:
            img = cv2.imread(path)
            if img is not None:
                self.video_widget.set_frame(img)

    def _on_mode_changed(self, mode):
        is_speed = (mode == "车速检测")
        self.video_widget.set_show_line(is_speed)
        if self.current_processor and hasattr(self.current_processor, "line_y_ratio"):
            self.current_processor.line_y_ratio = self.control_panel.get_line_ratio()
        if self.current_processor and hasattr(self.current_processor, "pixels_per_meter"):
            self.current_processor.pixels_per_meter = self.control_panel.get_pixels_per_meter()

    def _on_line_ratio_changed(self, ratio):
        self.config.set("line_y_ratio", ratio)
        if self.current_processor and hasattr(self.current_processor, "line_y_ratio"):
            self.current_processor.line_y_ratio = ratio

    def _on_ppm_changed(self, value):
        self.config.set("pixels_per_meter", value)
        if self.current_processor and hasattr(self.current_processor, "pixels_per_meter"):
            self.current_processor.pixels_per_meter = value

    def _on_tracker_changed(self, tracker: str):
        self.config.set("tracker", tracker)

        # 未运行时只更新配置即可
        if not (self.is_streaming or self.is_processing):
            return

        # 运行中切换：需要弹确认，确认后必须重建 processor 才能真正生效
        reply = QMessageBox.question(
            self, "切换跟踪算法",
            f"正在运行中。切换为 {tracker.upper()} 需要重启当前任务，是否继续？",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        )
        if reply != QMessageBox.StandardButton.Yes:
            # 撤回 UI 选择
            current = self.current_processor.tracker if self.current_processor and hasattr(self.current_processor, "tracker") else "bytetrack"
            self.control_panel.tracker_changed.disconnect(self._on_tracker_changed)
            self.control_panel.set_tracker(current)
            self.control_panel.tracker_changed.connect(self._on_tracker_changed)
            return

        # 实时流：停掉再用新参数重启
        if self.is_streaming:
            url = self.control_panel.get_url() or 0
            self._stop_stream()
            self._start_stream(url)
        elif self.is_processing and self.file_worker:
            # 文件处理：取消并重启当前任务
            self.file_worker.cancel()
            QThreadPool.globalInstance().waitForDone(2000)
            self._process_next_task()

        self.log_panel.append_info(f"跟踪算法已切换为: {tracker.upper()}")

    @staticmethod
    def _load_true_speeds(path: str):
        """从 CSV 加载真实速度标定数据，格式：count,speed"""
        if not path or not os.path.exists(path):
            return None
        try:
            import csv
            true_speeds = {}
            with open(path, "r", encoding="utf-8") as f:
                reader = csv.reader(f)
                for row in reader:
                    if len(row) >= 2:
                        try:
                            idx = int(row[0].strip())
                            spd = float(row[1].strip())
                            true_speeds[idx] = spd
                        except ValueError:
                            continue
            return true_speeds if true_speeds else None
        except Exception as e:
            logging.getLogger().warning(f"加载真实速度标定文件失败: {e}")
            return None

    def _get_speed_config(self):
        """构建车速检测的通用配置"""
        cfg = {
            "line_y_ratio": self.control_panel.get_line_ratio(),
            "pixels_per_meter": self.control_panel.get_pixels_per_meter(),
            "true_speeds": self._load_true_speeds(self.config.get("true_speeds_path", "")),
            "tracker": self.control_panel.get_tracker(),
        }
        return cfg

    def _setup_logging(self):
        """将 Python 标准日志桥接到 GUI 日志面板"""
        level_name = self.config.get("log_level", "INFO")
        level = getattr(logging, level_name, logging.INFO)
        handler = self.log_panel.get_handler(level=level)
        root_logger = logging.getLogger()
        root_logger.setLevel(level)
        # 避免重复添加
        for h in root_logger.handlers[:]:
            if isinstance(h, type(handler)):
                root_logger.removeHandler(h)
        root_logger.addHandler(handler)

    def _on_toggle_pause(self):
        # 实时流暂停
        if self.is_streaming and self.stream_worker:
            if self.stream_worker.is_paused():
                self.stream_worker.resume()
                self.control_panel.set_paused(False)
                self.log_panel.append_info("实时流已继续")
                self._set_status("实时流处理中...", "busy")
            else:
                self.stream_worker.pause()
                self.control_panel.set_paused(True)
                self.log_panel.append_info("实时流已暂停")
                self._set_status("实时流已暂停", "ready")
        # 文件处理暂停
        elif self.is_processing and self.file_worker:
            if self._file_paused:
                self.file_worker.resume()
                self._file_paused = False
                self.control_panel.set_paused(False)
                self.log_panel.append_info("文件处理已继续")
                self._set_status("文件处理中...", "busy")
            else:
                self.file_worker.pause()
                self._file_paused = True
                self.control_panel.set_paused(True)
                self.log_panel.append_info("文件处理已暂停")
                self._set_status("文件处理已暂停", "ready")

    def _open_settings(self):
        dlg = SettingsDialog(self.config, self)
        if dlg.exec() == SettingsDialog.DialogCode.Accepted:
            self.log_panel.append_info("设置已保存")

    def _show_about(self):
        """弹出关于对话框"""
        dlg = QDialog(self)
        dlg.setWindowTitle("关于")
        dlg.setFixedSize(420, 320)
        dlg.setStyleSheet("""
            QDialog {
                background-color: #ffffff;
                border-radius: 12px;
            }
            QLabel {
                color: #333333;
            }
            QLabel#title {
                font-size: 18px;
                font-weight: bold;
                color: #07C160;
            }
            QLabel#version {
                font-size: 12px;
                color: #999999;
            }
            QLabel#author {
                font-size: 14px;
                color: #666666;
            }
            QLabel#copy {
                font-size: 11px;
                color: #aaaaaa;
            }
        """)

        layout = QHBoxLayout(dlg)
        layout.setSpacing(20)
        layout.setContentsMargins(24, 24, 24, 24)

        # 左侧 Logo
        logo_label = QLabel()
        if os.path.exists("mydog.png"):
            pixmap = QPixmap("mydog.png")
            if not pixmap.isNull():
                logo_label.setPixmap(pixmap.scaled(120, 120, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
        logo_label.setFixedSize(120, 120)
        layout.addWidget(logo_label)

        # 右侧信息
        info_layout = QVBoxLayout()
        info_layout.setSpacing(6)
        info_layout.setAlignment(Qt.AlignmentFlag.AlignVCenter)

        title = QLabel(version.APP_NAME)
        title.setObjectName("title")
        info_layout.addWidget(title)

        version_label = QLabel(f"版本号：v{version.VERSION}")
        version_label.setObjectName("version")
        info_layout.addWidget(version_label)

        info_layout.addSpacing(8)

        author = QLabel(f"作者：{version.AUTHOR}")
        author.setObjectName("author")
        info_layout.addWidget(author)

        email = QLabel(f"邮箱：{version.EMAIL}")
        email.setObjectName("author")
        info_layout.addWidget(email)

        # 按钮行
        btn_layout = QHBoxLayout()
        copy_btn = QPushButton("复制邮箱")
        copy_btn.setObjectName("primary")
        copy_btn.setFixedWidth(90)
        copy_btn.clicked.connect(lambda: (
            QApplication.clipboard().setText(version.EMAIL),
            QMessageBox.information(dlg, "提示", "邮箱已复制到剪贴板")
        ))
        btn_layout.addWidget(copy_btn)

        update_btn = QPushButton("检查更新")
        update_btn.setFixedWidth(90)
        update_btn.clicked.connect(lambda: QMessageBox.information(dlg, "检查更新", "当前已是最新版本"))
        btn_layout.addWidget(update_btn)

        btn_layout.addStretch()
        info_layout.addLayout(btn_layout)

        info_layout.addStretch()

        # 版权信息
        copy = QLabel(version.COPYRIGHT)
        copy.setObjectName("copy")
        info_layout.addWidget(copy)

        layout.addLayout(info_layout)

        dlg.exec()

    # =====================================================
    # 文件处理
    # =====================================================

    def _start_file_processing(self):
        if self.is_streaming:
            QMessageBox.warning(self, "提示", "请先停止当前视频流")
            return
        if self.is_processing:
            QMessageBox.warning(self, "提示", "当前已有正在处理的任务")
            return

        files = self.control_panel.get_all_files()
        if not files:
            QMessageBox.warning(self, "提示", "请先在文件队列中添加文件")
            return

        self._task_queue = files
        self._current_task_index = 0
        self._process_next_task()

    def _process_next_task(self):
        """处理队列中的当前任务"""
        if self._current_task_index >= len(self._task_queue):
            # 全部完成
            self.video_widget.hide_loading()
            self.control_panel.set_status("全部完成")
            self._set_status("全部完成", "ok")
            self.log_panel.append_success(f"批量处理完成，共 {len(self._task_queue)} 个文件")
            self._task_queue = []
            self._current_task_index = -1
            return

        file_path = self._task_queue[self._current_task_index]
        mode = self.control_panel.get_mode()
        model_path = None
        worker_config = {}

        try:
            if mode == "自定义模型":
                model_path = self.config.get("custom_model_path")
                if not model_path or not os.path.exists(model_path):
                    model_path, _ = QFileDialog.getOpenFileName(
                        self, "选择模型权重", "",
                        "模型文件 (*.pt *.pth *.onnx *.h5 *.pb *.ckpt)"
                    )
                    if not model_path:
                        self._on_worker_error("批量处理中断：未选择模型")
                        return
                    self.config.set("custom_model_path", model_path)
            elif mode == "车速检测":
                model_path = self.control_panel.get_model_path() or self.config.get("speed_model_path", "yolo11n.pt")
                worker_config = self._get_speed_config()
        except Exception as e:
            self.log_panel.append_error(f"初始化失败: {e}")
            return

        self.is_processing = True
        self.control_panel.set_streaming(True)
        self.control_panel.pause_btn.setEnabled(True)
        self._file_paused = False
        self.control_panel.set_paused(False)
        self.control_panel.set_progress(0)
        self.control_panel.set_status(f"处理中 ({self._current_task_index + 1}/{len(self._task_queue)})")
        self._set_status(f"处理中 ({self._current_task_index + 1}/{len(self._task_queue)})", "busy")
        self.control_panel.set_file_status(file_path, "processing")
        self.log_panel.append_info(f"开始处理 [{self._current_task_index + 1}/{len(self._task_queue)}]: {os.path.basename(file_path)} [模式: {mode}]")
        self.video_widget.show_loading("正在加载模型...")

        self.file_worker = FileProcessorWorker(
            file_path=file_path, mode=mode, model_path=model_path,
            config=worker_config,
            preview_interval=self.config.get("preview_update_interval", 5)
        )
        self.file_worker.signals.progress.connect(self.control_panel.set_progress)
        self.file_worker.signals.frame_ready.connect(self.video_widget.set_frame)
        self.file_worker.signals.stats.connect(self._on_worker_stats)
        self.file_worker.signals.finished.connect(self._on_file_finished)
        self.file_worker.signals.error.connect(self._on_worker_error)
        self.file_worker.signals.log.connect(self.log_panel.append_info)

        QThreadPool.globalInstance().start(self.file_worker)

    def _on_file_finished(self, result):
        self.is_processing = False
        self.control_panel.set_streaming(False)
        self.control_panel.pause_btn.setEnabled(False)
        self.control_panel.set_paused(False)
        self.control_panel.set_progress(100)

        # 当前正在处理的文件标记为完成
        if 0 <= self._current_task_index < len(self._task_queue):
            current_path = self._task_queue[self._current_task_index]
            if result is None:
                self.control_panel.set_file_status(current_path, "pending")
            else:
                self.control_panel.set_file_status(current_path, "done")

        if result is None:
            self.log_panel.append_warning("处理已取消")
            self._task_queue = []
            self._current_task_index = -1
            return

        self.last_output = result
        if isinstance(result, str):
            self.log_panel.append_success(f"视频已保存: {result}")
        else:
            self.log_panel.append_success("图片处理完成")
            self.video_widget.set_frame(result)

        # 自动处理下一个
        self._current_task_index += 1
        self._process_next_task()

    # =====================================================
    # 实时流处理
    # =====================================================

    def _start_stream(self, source):
        if self.is_processing:
            QMessageBox.warning(self, "提示", "请先停止当前文件处理")
            return
        if self.is_streaming:
            QMessageBox.warning(self, "提示", "当前已有正在运行的视频流")
            return

        # 显示加载蒙层
        self.video_widget.show_loading("正在连接视频流...")

        mode = self.control_panel.get_mode()
        model_path = None
        processor_config = {}

        try:
            if mode == "自定义模型":
                model_path = self.config.get("custom_model_path")
                if not model_path or not os.path.exists(model_path):
                    model_path, _ = QFileDialog.getOpenFileName(
                        self, "选择模型权重", "",
                        "模型文件 (*.pt *.pth *.onnx *.h5 *.pb *.ckpt)"
                    )
                    if not model_path:
                        return
                    self.config.set("custom_model_path", model_path)
            elif mode == "车速检测":
                model_path = self.control_panel.get_model_path() or self.config.get("speed_model_path", "yolo11n.pt")
                processor_config = self._get_speed_config()
        except Exception as e:
            self.log_panel.append_error(f"初始化失败: {e}")
            return

        try:
            self.current_processor = get_processor(mode, model_path=model_path, config=processor_config)
        except Exception as e:
            self.log_panel.append_error(f"创建处理器失败: {e}")
            return

        self.is_streaming = True
        self.control_panel.set_streaming(True)
        self._set_status("实时流处理中...", "busy")
        self.log_panel.append_info(f"启动视频流: {source}")

        # 连接跟踪统计回调
        if self.current_processor and hasattr(self.current_processor, "on_tracking_stats"):
            self.current_processor.on_tracking_stats = self._on_tracking_stats

        self.stream_worker = StreamWorker(source, self.current_processor)
        self.stream_worker.frame_ready.connect(self._on_stream_frame)
        self.stream_worker.stats.connect(self._on_worker_stats)
        self.stream_worker.error.connect(self._on_worker_error)
        self.stream_worker.stopped_signal.connect(self._on_stream_stopped)
        self.stream_worker.log.connect(self.log_panel.append_info)
        self.stream_worker.start()

    def _on_stream_frame(self, frame, fps):
        self.video_widget.set_frame(frame)
        self.video_widget.hide_loading()
        # 转发检测数据用于悬停查看
        if self.current_processor and hasattr(self.current_processor, "last_detections"):
            self.video_widget.update_detections(self.current_processor.last_detections)
        self._update_fps_label(fps)
        self.performance_panel.update_fps(fps)

    def _on_tracking_stats(self, active, lost, idsw, total_ids):
        self.track_stats_label.setText(
            f"Active: {active} | Lost: {lost} | IDSW: {idsw}"
        )

    def _stop_stream(self):
        if self.stream_worker is not None:
            self.stream_worker.stop()
            self.stream_worker = None

        if self.current_processor and hasattr(self.current_processor, "generate_report"):
            try:
                self.current_processor.generate_report()
                self.log_panel.append_info("报告已生成到 report/ 目录")
            except Exception as e:
                self.log_panel.append_warning(f"生成报告失败: {e}")

        self.is_streaming = False
        self.control_panel.set_streaming(False)
        self._set_status("就绪", "ready")
        self._update_fps_label(None)
        self.track_stats_label.setText("Active: -- | Lost: -- | IDSW: --")
        self.log_panel.append_info("视频流已停止")

    def _on_stream_stopped(self):
        if self.is_streaming:
            self.is_streaming = False
            self.control_panel.set_streaming(False)
            self._set_status("就绪", "ready")
            self._update_fps_label(None)

    # =====================================================
    # 结果保存与错误处理
    # =====================================================

    def _save_result(self):
        if self.last_output is None:
            QMessageBox.warning(self, "提示", "暂无处理结果")
            return

        try:
            if isinstance(self.last_output, str):
                save_path, _ = QFileDialog.getSaveFileName(
                    self, "保存视频", self.last_output,
                    "MP4 (*.mp4);;AVI (*.avi)"
                )
                if save_path:
                    shutil.copy(self.last_output, save_path)
                    self.log_panel.append_success(f"视频已复制到: {save_path}")
            else:
                save_path, _ = QFileDialog.getSaveFileName(
                    self, "保存图片", "result.png",
                    "PNG (*.png);;JPEG (*.jpg)"
                )
                if save_path:
                    cv2.imwrite(save_path, self.last_output)
                    self.log_panel.append_success(f"图片已保存: {save_path}")
        except Exception as e:
            self.log_panel.append_error(f"保存失败: {e}")
            show_error(
                "保存失败",
                "无法保存处理结果到指定位置。请检查文件路径和磁盘空间。",
                f"详细错误信息：\n{type(e).__name__}: {e}",
                self
            )

    def _on_worker_error(self, error_msg):
        # 当前任务标记失败
        if 0 <= self._current_task_index < len(self._task_queue):
            self.control_panel.set_file_status(
                self._task_queue[self._current_task_index], "failed"
            )

        self.is_processing = False
        self.is_streaming = False
        self.control_panel.set_streaming(False)
        self.control_panel.pause_btn.setEnabled(False)
        self.control_panel.set_paused(False)
        self._set_status("错误", "error")
        self._update_fps_label(None)
        self.video_widget.hide_loading()
        self.log_panel.append_error(f"错误: {error_msg}")

        # 友好错误对话框
        show_error(
            "处理失败",
            "视频或图像处理过程中发生错误。可能是文件损坏、模型加载失败或内存不足。",
            f"详细错误信息：\n{error_msg}",
            self
        )

        # 出错时清空队列，避免无限循环
        self._task_queue = []
        self._current_task_index = -1

    def _on_worker_stats(self, stats: dict):
        """接收性能统计并更新面板"""
        infer_ms = stats.get("infer_ms")
        if infer_ms is not None:
            self.performance_panel.update_inference(infer_ms)
        # 文件处理时也转发检测数据
        if self.current_processor and hasattr(self.current_processor, "last_detections"):
            self.video_widget.update_detections(self.current_processor.last_detections)

    def _on_screenshot_taken(self, path: str):
        """截图保存后的回调"""
        self.log_panel.append_success(f"截图已保存: {path}")

    def _on_video_fullscreen(self, fullscreen: bool):
        """视频全屏状态切换"""
        if fullscreen:
            # 全屏时隐藏菜单栏、状态栏、控制面板
            self.menuBar().hide()
            self.status_bar.hide()
            self.control_panel.hide()
            self.right_splitter.setHandleWidth(0)
            self.showFullScreen()
        else:
            self.menuBar().show()
            self.status_bar.show()
            self.control_panel.show()
            self.right_splitter.setHandleWidth(3)
            self.showNormal()

    def _on_export_excel(self):
        if self.current_processor and hasattr(self.current_processor, "export_excel"):
            path, _ = QFileDialog.getSaveFileName(
                self, "导出 Excel", "speed_estimation.xlsx",
                "Excel (*.xlsx)"
            )
            if path:
                try:
                    self.current_processor.export_excel(path)
                    self.log_panel.append_success(f"Excel 已导出: {path}")
                except Exception as e:
                    self.log_panel.append_error(f"导出 Excel 失败: {e}")
                    show_error(
                        "导出 Excel 失败",
                        "无法将数据导出为 Excel 文件。请检查文件路径和写入权限。",
                        f"详细错误信息：\n{type(e).__name__}: {e}",
                        self
                    )
        else:
            QMessageBox.warning(self, "提示", "当前模式不支持导出 Excel")

    def _on_export_json(self):
        if self.current_processor and hasattr(self.current_processor, "export_json"):
            path, _ = QFileDialog.getSaveFileName(
                self, "导出 JSON", "speed_estimation.json",
                "JSON (*.json)"
            )
            if path:
                try:
                    self.current_processor.export_json(path)
                    self.log_panel.append_success(f"JSON 已导出: {path}")
                except Exception as e:
                    self.log_panel.append_error(f"导出 JSON 失败: {e}")
                    show_error(
                        "导出 JSON 失败",
                        "无法将数据导出为 JSON 文件。请检查文件路径和写入权限。",
                        f"详细错误信息：\n{type(e).__name__}: {e}",
                        self
                    )
        else:
            QMessageBox.warning(self, "提示", "当前模式不支持导出 JSON")

    def _on_model_path_changed(self, path: str):
        self.config.set("speed_model_path", path)
