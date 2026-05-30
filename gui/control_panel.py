# -*- coding: utf-8 -*-
"""
左侧控制面板
包含模式切换、参数配置、批量文件队列与实时流（Tab 分流）、操作区
"""

import os
import subprocess
import sys

from PyQt6.QtCore import pyqtSignal, Qt
from PyQt6.QtGui import QAction, QKeySequence, QShortcut, QColor, QIcon
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QGroupBox, QLabel, QPushButton,
    QComboBox, QProgressBar, QSlider, QDoubleSpinBox, QLineEdit, QFileDialog,
    QListWidget, QListWidgetItem, QTabWidget, QMenu, QToolButton, QSizePolicy,
    QStyle
)

from gui.theme import Color


# 文件状态常量
FILE_STATUS_PENDING = "pending"
FILE_STATUS_PROCESSING = "processing"
FILE_STATUS_DONE = "done"
FILE_STATUS_FAILED = "failed"

_STATUS_PREFIX = {
    FILE_STATUS_PENDING: "○",
    FILE_STATUS_PROCESSING: "▶",
    FILE_STATUS_DONE: "✓",
    FILE_STATUS_FAILED: "✗",
}

_STATUS_COLOR = {
    FILE_STATUS_PENDING: Color.TEXT_MUTED,
    FILE_STATUS_PROCESSING: Color.INFO,
    FILE_STATUS_DONE: Color.PRIMARY,
    FILE_STATUS_FAILED: Color.ERROR,
}

_MODE_DESC = {
    "去雾": "暗通道先验算法，移除画面雾气、还原对比度",
    "去雨": "形态学滤波 + 修复，去除雨线",
    "去雾 + 去雨": "先去雨再去雾，适合恶劣天气视频",
    "自定义模型": "加载自有 YOLO 权重做目标检测",
    "车速检测": "YOLO 跟踪 + 标定线，估算车辆速度并计数",
}


class ControlPanel(QWidget):
    """主界面左侧控制面板"""

    file_selected = pyqtSignal(str)
    mode_changed = pyqtSignal(str)
    start_processing = pyqtSignal()
    save_result = pyqtSignal()
    start_stream = pyqtSignal(object)  # int or str
    stop_stream = pyqtSignal()
    line_ratio_changed = pyqtSignal(float)
    pixels_per_meter_changed = pyqtSignal(float)
    tracker_changed = pyqtSignal(str)
    toggle_pause = pyqtSignal()
    model_path_changed = pyqtSignal(str)
    export_excel = pyqtSignal()
    export_json = pyqtSignal()
    open_model_manager = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedWidth(340)
        self._setup_ui()
        self._connect_internal()

    # ==================================================================
    # UI 构建
    # ==================================================================

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(10)
        layout.setAlignment(Qt.AlignmentFlag.AlignTop)

        layout.addWidget(self._build_mode_group())
        layout.addWidget(self._build_param_group())
        layout.addWidget(self._build_workflow_tabs())
        layout.addWidget(self._build_action_group())
        layout.addStretch()

    # --- 模式组 ---
    def _build_mode_group(self) -> QGroupBox:
        group = QGroupBox("处理模式")
        v = QVBoxLayout(group)
        self.mode_combo = QComboBox()
        self.mode_combo.addItems(["去雾", "去雨", "去雾 + 去雨", "自定义模型", "车速检测"])
        v.addWidget(self.mode_combo)

        self.mode_desc_label = QLabel(_MODE_DESC.get("去雾", ""))
        self.mode_desc_label.setWordWrap(True)
        self.mode_desc_label.setStyleSheet(f"color: {Color.TEXT_MUTED}; font-size: 11px;")
        v.addWidget(self.mode_desc_label)
        return group

    # --- 标定参数组（车速检测专用，可折叠）---
    def _build_param_group(self) -> QGroupBox:
        group = QGroupBox("标定参数")
        group.setCheckable(True)
        group.setChecked(True)
        group.toggled.connect(lambda checked: self._toggle_group_content(group, checked))
        v = QVBoxLayout(group)

        # 模型权重
        model_layout = QHBoxLayout()
        model_layout.addWidget(QLabel("模型权重:"))
        self.model_combo = QComboBox()
        self.model_combo.setEditable(False)
        self.model_combo.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self._add_model_option("yolo11n.pt")
        model_layout.addWidget(self.model_combo, 1)

        browse_model_btn = QToolButton()
        browse_model_btn.setText("...")
        browse_model_btn.setToolTip("浏览选择本地模型文件")
        browse_model_btn.clicked.connect(self._browse_model)
        model_layout.addWidget(browse_model_btn)

        manage_btn = QToolButton()
        manage_btn.setText("⚙")
        manage_btn.setToolTip("打开模型库管理")
        manage_btn.clicked.connect(self.open_model_manager.emit)
        model_layout.addWidget(manage_btn)
        v.addLayout(model_layout)

        # 模型路径副标签（完整路径）
        self.model_path_hint = QLabel("yolo11n.pt")
        self.model_path_hint.setStyleSheet(f"color: {Color.TEXT_MUTED}; font-size: 11px;")
        self.model_path_hint.setWordWrap(False)
        v.addWidget(self.model_path_hint)

        # 跟踪算法
        tracker_layout = QHBoxLayout()
        tracker_layout.addWidget(QLabel("跟踪算法:"))
        self.tracker_combo = QComboBox()
        self.tracker_combo.addItems(["ByteTrack", "BoT-SORT", "DeepSORT"])
        tracker_layout.addWidget(self.tracker_combo)
        v.addLayout(tracker_layout)

        # 检测线位置
        line_layout = QHBoxLayout()
        line_layout.addWidget(QLabel("检测线位置:"))
        self.line_slider = QSlider(Qt.Orientation.Horizontal)
        self.line_slider.setRange(0, 100)
        self.line_slider.setValue(50)
        line_layout.addWidget(self.line_slider)
        self.line_value_label = QLabel("50%")
        self.line_value_label.setFixedWidth(40)
        line_layout.addWidget(self.line_value_label)
        v.addLayout(line_layout)

        # 像素比例
        ppm_layout = QHBoxLayout()
        ppm_layout.addWidget(QLabel("像素比例(px/m):"))
        self.ppm_spin = QDoubleSpinBox()
        self.ppm_spin.setRange(1.0, 500.0)
        self.ppm_spin.setValue(15.0)
        self.ppm_spin.setDecimals(2)
        self.ppm_spin.setSingleStep(1.0)
        ppm_layout.addWidget(self.ppm_spin)
        v.addLayout(ppm_layout)

        self.param_group = group
        group.setVisible(False)
        return group

    # --- 工作流 Tab：批量文件 / 实时视频 ---
    def _build_workflow_tabs(self) -> QTabWidget:
        tabs = QTabWidget()
        tabs.addTab(self._build_file_tab(), "批量文件")
        tabs.addTab(self._build_stream_tab(), "实时视频")
        self.workflow_tabs = tabs
        return tabs

    def _build_file_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(8, 8, 8, 8)

        self.file_list = QListWidget()
        self.file_list.setMaximumHeight(160)
        self.file_list.setAcceptDrops(True)
        self.file_list.setDragDropMode(QListWidget.DragDropMode.InternalMove)
        self.file_list.setSelectionMode(QListWidget.SelectionMode.ExtendedSelection)
        self.file_list.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.file_list.dragEnterEvent = self._drag_enter_event
        self.file_list.dragMoveEvent = self._drag_move_event
        self.file_list.dropEvent = self._drop_event
        self.file_list.customContextMenuRequested.connect(self._show_file_menu)
        self.file_list.itemDoubleClicked.connect(self._open_file_location)
        layout.addWidget(self.file_list)

        # 空状态提示通过 QListWidget 不直接支持，改为占位提示标签
        self.file_empty_hint = QLabel("拖拽文件到这里 或 点击下方「添加文件」")
        self.file_empty_hint.setStyleSheet(f"color: {Color.TEXT_MUTED}; font-size: 11px;")
        self.file_empty_hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.file_empty_hint)

        # 按钮栏
        btn_row = QHBoxLayout()
        add_btn = QPushButton("添加文件")
        add_btn.clicked.connect(self._add_files)
        btn_row.addWidget(add_btn)

        self.remove_btn = QPushButton("删除")
        self.remove_btn.clicked.connect(self._remove_selected)
        btn_row.addWidget(self.remove_btn)

        clear_btn = QPushButton("清空")
        clear_btn.clicked.connect(self._clear_files)
        btn_row.addWidget(clear_btn)
        layout.addLayout(btn_row)

        # 上下移
        order_row = QHBoxLayout()
        up_btn = QToolButton()
        up_btn.setText("↑")
        up_btn.setToolTip("上移")
        up_btn.clicked.connect(lambda: self._move_selected(-1))
        order_row.addWidget(up_btn)

        down_btn = QToolButton()
        down_btn.setText("↓")
        down_btn.setToolTip("下移")
        down_btn.clicked.connect(lambda: self._move_selected(1))
        order_row.addWidget(down_btn)
        order_row.addStretch()
        layout.addLayout(order_row)

        # Delete 键支持
        QShortcut(QKeySequence(Qt.Key.Key_Delete), self.file_list,
                  activated=self._remove_selected)
        return page

    def _build_stream_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(8, 8, 8, 8)

        cam_btn = QPushButton("打开摄像头")
        cam_btn.clicked.connect(lambda: self.start_stream.emit(0))
        layout.addWidget(cam_btn)

        url_layout = QHBoxLayout()
        url_layout.addWidget(QLabel("URL:"))
        self.url_edit = QLineEdit()
        self.url_edit.setPlaceholderText("rtsp://...")
        url_layout.addWidget(self.url_edit)
        layout.addLayout(url_layout)

        stream_btn_layout = QHBoxLayout()
        self.start_stream_btn = QPushButton("启动网络流")
        self.start_stream_btn.clicked.connect(self._on_start_url_stream)
        stream_btn_layout.addWidget(self.start_stream_btn)

        self.stop_stream_btn = QPushButton("停止")
        self.stop_stream_btn.clicked.connect(self.stop_stream.emit)
        self.stop_stream_btn.setEnabled(False)
        stream_btn_layout.addWidget(self.stop_stream_btn)
        layout.addLayout(stream_btn_layout)

        layout.addStretch()
        return page

    # --- 操作组 ---
    def _build_action_group(self) -> QGroupBox:
        group = QGroupBox("操作")
        v = QVBoxLayout(group)

        self.process_btn = QPushButton("开始处理")
        self.process_btn.setObjectName("primary")
        self.process_btn.setMinimumHeight(36)
        self.process_btn.clicked.connect(self.start_processing.emit)
        v.addWidget(self.process_btn)

        # 暂停 + 保存 一行（次要操作）
        secondary_row = QHBoxLayout()
        self.pause_btn = QPushButton("暂停")
        self.pause_btn.setEnabled(False)
        self.pause_btn.clicked.connect(self.toggle_pause.emit)
        secondary_row.addWidget(self.pause_btn)

        self.save_btn = QPushButton("保存结果")
        self.save_btn.clicked.connect(self.save_result.emit)
        secondary_row.addWidget(self.save_btn)
        v.addLayout(secondary_row)

        # 导出菜单（合并 Excel/JSON）
        self.export_btn = QToolButton()
        self.export_btn.setText("导出  ▾")
        self.export_btn.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        export_menu = QMenu(self.export_btn)
        act_xlsx = QAction("导出为 Excel (.xlsx)", self.export_btn)
        act_xlsx.triggered.connect(self.export_excel.emit)
        act_json = QAction("导出为 JSON (.json)", self.export_btn)
        act_json.triggered.connect(self.export_json.emit)
        export_menu.addAction(act_xlsx)
        export_menu.addAction(act_json)
        self.export_btn.setMenu(export_menu)
        self.export_btn.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        v.addWidget(self.export_btn)

        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        v.addWidget(self.progress)

        self.status_label = QLabel("就绪")
        self.status_label.setStyleSheet(f"color: {Color.INFO};")
        v.addWidget(self.status_label)
        return group

    # ==================================================================
    # 内部信号连接
    # ==================================================================

    def _connect_internal(self):
        self.mode_combo.currentTextChanged.connect(self._on_mode_changed)
        self.line_slider.valueChanged.connect(self._on_line_slider_changed)
        self.ppm_spin.valueChanged.connect(self.pixels_per_meter_changed.emit)
        self.tracker_combo.currentTextChanged.connect(self._on_tracker_changed)
        self.model_combo.currentIndexChanged.connect(self._on_model_combo_changed)

    def _on_tracker_changed(self, text: str):
        mapping = {
            "ByteTrack": "bytetrack",
            "BoT-SORT": "botsort",
            "DeepSORT": "deepsort"
        }
        self.tracker_changed.emit(mapping.get(text, "bytetrack"))

    def _on_model_combo_changed(self, _idx: int):
        path = self.model_combo.currentData(Qt.ItemDataRole.UserRole) or self.model_combo.currentText()
        self.model_path_hint.setText(path)
        self.model_path_hint.setToolTip(path)
        self.model_path_changed.emit(path)

    def _add_model_option(self, path: str):
        """向模型 combo 添加一项，display 仅显示文件名，UserRole 存完整路径"""
        if not path:
            return
        # 去重
        for i in range(self.model_combo.count()):
            if self.model_combo.itemData(i, Qt.ItemDataRole.UserRole) == path:
                return
        name = os.path.basename(path) or path
        self.model_combo.addItem(name)
        idx = self.model_combo.count() - 1
        self.model_combo.setItemData(idx, path, Qt.ItemDataRole.UserRole)
        self.model_combo.setItemData(idx, path, Qt.ItemDataRole.ToolTipRole)

    def _browse_model(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "选择模型权重", "",
            "模型文件 (*.pt *.pth *.onnx)"
        )
        if path:
            self._add_model_option(path)
            # 切到刚加的项
            for i in range(self.model_combo.count()):
                if self.model_combo.itemData(i, Qt.ItemDataRole.UserRole) == path:
                    self.model_combo.setCurrentIndex(i)
                    break

    # ==================================================================
    # 文件队列操作
    # ==================================================================

    def _add_files(self):
        paths, _ = QFileDialog.getOpenFileNames(
            self, "选择文件", "",
            "媒体文件 (*.jpg *.png *.jpeg *.bmp *.mp4 *.avi *.mov *.mkv)"
        )
        for path in paths:
            self._append_file_item(path)
        if paths:
            self.file_selected.emit(paths[0])
        self._refresh_empty_hint()

    def _append_file_item(self, path: str):
        if self._file_in_list(path):
            return
        item = QListWidgetItem()
        item.setData(Qt.ItemDataRole.UserRole, path)
        item.setData(Qt.ItemDataRole.UserRole + 1, FILE_STATUS_PENDING)
        item.setToolTip(path)
        self._apply_item_status(item, FILE_STATUS_PENDING)
        self.file_list.addItem(item)

    def _apply_item_status(self, item: QListWidgetItem, status: str):
        path = item.data(Qt.ItemDataRole.UserRole)
        prefix = _STATUS_PREFIX.get(status, "○")
        item.setText(f"{prefix} {os.path.basename(path)}")
        item.setForeground(QColor(_STATUS_COLOR.get(status, Color.TEXT_PRIMARY)))
        item.setData(Qt.ItemDataRole.UserRole + 1, status)

    def set_file_status(self, path: str, status: str):
        """外部调用：标记某文件的处理状态"""
        for i in range(self.file_list.count()):
            it = self.file_list.item(i)
            if it.data(Qt.ItemDataRole.UserRole) == path:
                self._apply_item_status(it, status)
                break

    def reset_file_statuses(self):
        for i in range(self.file_list.count()):
            self._apply_item_status(self.file_list.item(i), FILE_STATUS_PENDING)

    def _remove_selected(self):
        for it in self.file_list.selectedItems():
            self.file_list.takeItem(self.file_list.row(it))
        self._refresh_empty_hint()

    def _move_selected(self, delta: int):
        rows = sorted({self.file_list.row(it) for it in self.file_list.selectedItems()},
                      reverse=(delta > 0))
        for row in rows:
            new_row = row + delta
            if 0 <= new_row < self.file_list.count():
                item = self.file_list.takeItem(row)
                self.file_list.insertItem(new_row, item)
                item.setSelected(True)

    def _clear_files(self):
        self.file_list.clear()
        self._refresh_empty_hint()

    def _file_in_list(self, path: str) -> bool:
        for i in range(self.file_list.count()):
            if self.file_list.item(i).data(Qt.ItemDataRole.UserRole) == path:
                return True
        return False

    def _refresh_empty_hint(self):
        self.file_empty_hint.setVisible(self.file_list.count() == 0)

    def _show_file_menu(self, pos):
        item = self.file_list.itemAt(pos)
        if not item:
            return
        menu = QMenu(self.file_list)
        act_open = QAction("打开文件位置", menu)
        act_open.triggered.connect(lambda: self._open_file_location(item))
        menu.addAction(act_open)
        act_remove = QAction("从列表删除", menu)
        act_remove.triggered.connect(self._remove_selected)
        menu.addAction(act_remove)
        menu.exec(self.file_list.mapToGlobal(pos))

    def _open_file_location(self, item):
        if isinstance(item, QListWidgetItem):
            path = item.data(Qt.ItemDataRole.UserRole)
        else:
            return
        if not path or not os.path.exists(path):
            return
        if sys.platform == "win32":
            subprocess.Popen(["explorer", "/select,", os.path.normpath(path)])
        elif sys.platform == "darwin":
            subprocess.Popen(["open", "-R", path])
        else:
            subprocess.Popen(["xdg-open", os.path.dirname(path)])

    # ==================================================================
    # 拖拽
    # ==================================================================

    def _drag_enter_event(self, event):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
        else:
            QListWidget.dragEnterEvent(self.file_list, event)

    def _drag_move_event(self, event):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
        else:
            QListWidget.dragMoveEvent(self.file_list, event)

    def _drop_event(self, event):
        if event.mimeData().hasUrls():
            for url in event.mimeData().urls():
                path = url.toLocalFile()
                if path.lower().endswith((".jpg", ".jpeg", ".png", ".bmp", ".mp4", ".avi", ".mov", ".mkv")):
                    self._append_file_item(path)
            self._refresh_empty_hint()
            if self.file_list.count() > 0:
                first = self.file_list.item(0).data(Qt.ItemDataRole.UserRole)
                self.file_selected.emit(first)
            event.acceptProposedAction()
        else:
            # 内部排序
            QListWidget.dropEvent(self.file_list, event)

    # ==================================================================
    # 模式切换
    # ==================================================================

    def _on_mode_changed(self, mode: str):
        is_speed = (mode == "车速检测")
        self.param_group.setVisible(is_speed)
        self.mode_desc_label.setText(_MODE_DESC.get(mode, ""))
        self.mode_changed.emit(mode)

    def _on_line_slider_changed(self, value: int):
        ratio = value / 100.0
        self.line_value_label.setText(f"{value}%")
        self.line_ratio_changed.emit(ratio)

    def _on_start_url_stream(self):
        url = self.url_edit.text().strip()
        if url:
            self.start_stream.emit(url)

    def _toggle_group_content(self, group: QGroupBox, expanded: bool):
        """折叠/展开 GroupBox 子控件（保留外框与标题）"""
        for child in group.findChildren(QWidget):
            if child is group:
                continue
            child.setVisible(expanded)

    # ==================================================================
    # 外部调用接口
    # ==================================================================

    def set_file_path(self, path: str):
        self.file_list.clear()
        if path and os.path.exists(path):
            self._append_file_item(path)
        self._refresh_empty_hint()

    def get_file_path(self) -> str:
        item = self.file_list.currentItem()
        if item is None and self.file_list.count() > 0:
            item = self.file_list.item(0)
        return item.data(Qt.ItemDataRole.UserRole) if item else ""

    def get_all_files(self) -> list:
        return [
            self.file_list.item(i).data(Qt.ItemDataRole.UserRole)
            for i in range(self.file_list.count())
        ]

    def remove_current_file(self):
        row = self.file_list.currentRow()
        if row >= 0:
            self.file_list.takeItem(row)
        self._refresh_empty_hint()

    def get_mode(self) -> str:
        return self.mode_combo.currentText()

    def set_mode(self, mode: str):
        idx = self.mode_combo.findText(mode)
        if idx >= 0:
            self.mode_combo.setCurrentIndex(idx)

    def get_url(self) -> str:
        return self.url_edit.text().strip()

    def set_url(self, url: str):
        self.url_edit.setText(url)

    def get_line_ratio(self) -> float:
        return self.line_slider.value() / 100.0

    def set_line_ratio(self, ratio: float):
        self.line_slider.setValue(int(ratio * 100))

    def get_pixels_per_meter(self) -> float:
        return self.ppm_spin.value()

    def set_pixels_per_meter(self, value: float):
        self.ppm_spin.setValue(value)

    def get_tracker(self) -> str:
        mapping = {
            "ByteTrack": "bytetrack",
            "BoT-SORT": "botsort",
            "DeepSORT": "deepsort"
        }
        return mapping.get(self.tracker_combo.currentText(), "bytetrack")

    def set_tracker(self, tracker: str):
        reverse = {
            "bytetrack": "ByteTrack",
            "botsort": "BoT-SORT",
            "deepsort": "DeepSORT"
        }
        name = reverse.get(tracker, "ByteTrack")
        idx = self.tracker_combo.findText(name)
        if idx >= 0:
            self.tracker_combo.setCurrentIndex(idx)

    def get_model_path(self) -> str:
        path = self.model_combo.currentData(Qt.ItemDataRole.UserRole)
        return path or self.model_combo.currentText()

    def set_model_path(self, path: str):
        self._add_model_option(path)
        for i in range(self.model_combo.count()):
            if self.model_combo.itemData(i, Qt.ItemDataRole.UserRole) == path:
                self.model_combo.setCurrentIndex(i)
                break
        self.model_path_hint.setText(path)
        self.model_path_hint.setToolTip(path)

    def set_paused(self, paused: bool):
        self.pause_btn.setText("继续" if paused else "暂停")

    def set_progress(self, value: int):
        self.progress.setValue(value)

    def set_status(self, text: str):
        self.status_label.setText(text)

    def set_streaming(self, streaming: bool):
        self.start_stream_btn.setEnabled(not streaming)
        self.stop_stream_btn.setEnabled(streaming)
        self.process_btn.setEnabled(not streaming)
        if not streaming:
            self.pause_btn.setEnabled(False)
            self.pause_btn.setText("暂停")

