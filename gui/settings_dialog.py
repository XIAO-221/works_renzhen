# -*- coding: utf-8 -*-
"""
设置对话框
高级配置：模型路径、输出目录、日志级别、界面缩放
"""

import os

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QFormLayout, QLabel, QLineEdit,
    QPushButton, QComboBox, QFileDialog, QDialogButtonBox, QSlider
)

from gui.theme import Color, FontSize, get_scale, set_scale
from gui.styles import build_stylesheet


class SettingsDialog(QDialog):
    """系统设置对话框"""

    def __init__(self, config, parent=None):
        super().__init__(parent)
        self.config = config
        self.setWindowTitle("系统设置")
        self.setFixedSize(520, 340)
        self._setup_ui()
        self._load_values()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(12)

        form = QFormLayout()
        form.setSpacing(10)

        # 界面缩放
        scale_layout = QHBoxLayout()
        self.scale_slider = QSlider(Qt.Orientation.Horizontal)
        self.scale_slider.setRange(80, 200)
        self.scale_slider.setValue(int(get_scale() * 100))
        self.scale_label = QLabel(f"{self.scale_slider.value()}%")
        self.scale_label.setFixedWidth(50)
        self.scale_label.setStyleSheet(f"font-weight: bold; color: {Color.PRIMARY};")
        self.scale_slider.valueChanged.connect(
            lambda v: self.scale_label.setText(f"{v}%")
        )
        scale_layout.addWidget(self.scale_slider)
        scale_layout.addWidget(self.scale_label)
        form.addRow("界面缩放:", scale_layout)

        # 默认模型路径
        model_layout = QHBoxLayout()
        self.model_edit = QLineEdit()
        model_layout.addWidget(self.model_edit)
        model_btn = QPushButton("浏览...")
        model_btn.clicked.connect(self._browse_model)
        model_layout.addWidget(model_btn)
        form.addRow("默认模型路径:", model_layout)

        # 自定义模型路径
        custom_layout = QHBoxLayout()
        self.custom_edit = QLineEdit()
        custom_layout.addWidget(self.custom_edit)
        custom_btn = QPushButton("浏览...")
        custom_btn.clicked.connect(self._browse_custom_model)
        custom_layout.addWidget(custom_btn)
        form.addRow("自定义模型路径:", custom_layout)

        # 输出目录
        out_layout = QHBoxLayout()
        self.out_edit = QLineEdit()
        out_layout.addWidget(self.out_edit)
        out_btn = QPushButton("浏览...")
        out_btn.clicked.connect(self._browse_output)
        out_layout.addWidget(out_btn)
        form.addRow("输出目录:", out_layout)

        # 真实速度标定文件
        truth_layout = QHBoxLayout()
        self.truth_edit = QLineEdit()
        self.truth_edit.setPlaceholderText("可选：CSV 文件包含真实速度用于评估")
        truth_layout.addWidget(self.truth_edit)
        truth_btn = QPushButton("浏览...")
        truth_btn.clicked.connect(self._browse_truth)
        truth_layout.addWidget(truth_btn)
        form.addRow("真实速度标定:", truth_layout)

        # 日志级别
        self.log_combo = QComboBox()
        self.log_combo.addItems(["DEBUG", "INFO", "WARNING", "ERROR"])
        form.addRow("日志级别:", self.log_combo)

        layout.addLayout(form)
        layout.addStretch()

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self._on_accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _browse_model(self):
        path, _ = QFileDialog.getOpenFileName(self, "选择默认模型", "", "模型 (*.pt *.pth *.onnx)")
        if path:
            self.model_edit.setText(path)

    def _browse_custom_model(self):
        path, _ = QFileDialog.getOpenFileName(self, "选择自定义模型", "", "模型 (*.pt *.pth *.onnx)")
        if path:
            self.custom_edit.setText(path)

    def _browse_output(self):
        path = QFileDialog.getExistingDirectory(self, "选择输出目录")
        if path:
            self.out_edit.setText(path)

    def _browse_truth(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "选择真实速度标定文件", "", "CSV (*.csv)"
        )
        if path:
            self.truth_edit.setText(path)

    def _load_values(self):
        self.model_edit.setText(self.config.get("model_path", "yolo11n.pt"))
        self.custom_edit.setText(self.config.get("custom_model_path", ""))
        self.out_edit.setText(self.config.get("output_dir", "."))
        self.truth_edit.setText(self.config.get("true_speeds_path", ""))
        idx = self.log_combo.findText(self.config.get("log_level", "INFO"))
        if idx >= 0:
            self.log_combo.setCurrentIndex(idx)

    def _on_accept(self):
        # 保存缩放比例
        scale = self.scale_slider.value() / 100.0
        set_scale(scale)
        self.config.set("ui_scale", scale)

        self.config.set("model_path", self.model_edit.text())
        self.config.set("custom_model_path", self.custom_edit.text())
        self.config.set("output_dir", self.out_edit.text())
        self.config.set("true_speeds_path", self.truth_edit.text())
        self.config.set("log_level", self.log_combo.currentText())
        self.config.save()

        # 重构样式表并应用到全局
        app = self.window().windowHandle()
        if self.parent():
            from PyQt6.QtWidgets import QApplication
            QApplication.instance().setStyleSheet(build_stylesheet())

        self.accept()
