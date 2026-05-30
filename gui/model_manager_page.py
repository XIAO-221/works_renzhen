# -*- coding: utf-8 -*-
"""
模型管理页面
列出、添加、删除本地模型文件
"""

import os
from datetime import datetime

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QTableWidget, QTableWidgetItem,
    QPushButton, QFileDialog, QAbstractItemView, QMessageBox, QLabel
)


class ModelManagerPage(QWidget):
    def __init__(self, config, parent=None):
        super().__init__(parent)
        self.config = config
        self._setup_ui()
        self.refresh()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(12)

        # 标题
        title = QLabel("模型库管理")
        title.setStyleSheet("font-size: 16px; font-weight: bold; color: #333;")
        layout.addWidget(title)

        # 工具栏
        toolbar = QHBoxLayout()
        self.add_btn = QPushButton("添加模型")
        self.del_btn = QPushButton("删除选中")
        self.refresh_btn = QPushButton("刷新列表")
        self.add_btn.setObjectName("primary")
        toolbar.addWidget(self.add_btn)
        toolbar.addWidget(self.del_btn)
        toolbar.addStretch()
        toolbar.addWidget(self.refresh_btn)
        layout.addLayout(toolbar)

        # 模型列表
        self.table = QTableWidget()
        self.table.setColumnCount(4)
        self.table.setHorizontalHeaderLabels(["模型名称", "路径", "大小", "修改时间"])
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.verticalHeader().setVisible(False)
        layout.addWidget(self.table)

        self.add_btn.clicked.connect(self._add_model)
        self.del_btn.clicked.connect(self._delete_model)
        self.refresh_btn.clicked.connect(self.refresh)

    def refresh(self):
        self.table.setRowCount(0)
        models = self._scan_models()
        for row, info in enumerate(models):
            self.table.insertRow(row)
            self.table.setItem(row, 0, QTableWidgetItem(info["name"]))
            self.table.setItem(row, 1, QTableWidgetItem(info["path"]))
            self.table.setItem(row, 2, QTableWidgetItem(info["size"]))
            self.table.setItem(row, 3, QTableWidgetItem(info["mtime"]))
        self.table.resizeColumnsToContents()

    def _scan_models(self):
        models = []
        # 默认模型
        default_path = self.config.get("speed_model_path", "yolo11n.pt")
        if os.path.exists(default_path):
            models.append(self._get_file_info(default_path))

        # 自定义模型列表
        for path in self.config.get("custom_models", []):
            if os.path.exists(path):
                models.append(self._get_file_info(path))

        # 扫描 model_dir 目录
        model_dir = self.config.get("model_dir", "models")
        if os.path.isdir(model_dir):
            for name in os.listdir(model_dir):
                if name.endswith((".pt", ".pth", ".onnx")):
                    models.append(self._get_file_info(os.path.join(model_dir, name)))

        # 去重
        seen = set()
        unique = []
        for m in models:
            if m["path"] not in seen:
                seen.add(m["path"])
                unique.append(m)
        return unique

    @staticmethod
    def _get_file_info(path: str):
        stat = os.stat(path)
        size = stat.st_size
        if size < 1024 * 1024:
            size_str = f"{size / 1024:.1f} KB"
        else:
            size_str = f"{size / (1024 * 1024):.1f} MB"
        mtime = datetime.fromtimestamp(stat.st_mtime).strftime("%Y-%m-%d %H:%M")
        return {
            "name": os.path.basename(path),
            "path": path,
            "size": size_str,
            "mtime": mtime,
        }

    def _add_model(self):
        paths, _ = QFileDialog.getOpenFileNames(
            self, "选择模型文件", "",
            "模型权重 (*.pt *.pth *.onnx)"
        )
        if not paths:
            return
        custom = list(self.config.get("custom_models", []))
        changed = False
        for p in paths:
            if p not in custom:
                custom.append(p)
                changed = True
        if changed:
            self.config.set("custom_models", custom)
            self.config.save()
            self.refresh()

    def _delete_model(self):
        row = self.table.currentRow()
        if row < 0:
            QMessageBox.warning(self, "提示", "请先选择要删除的模型")
            return
        path = self.table.item(row, 1).text()
        reply = QMessageBox.question(
            self, "确认删除", f"确定从列表中移除该模型吗？\n{path}",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if reply == QMessageBox.StandardButton.Yes:
            custom = list(self.config.get("custom_models", []))
            if path in custom:
                custom.remove(path)
                self.config.set("custom_models", custom)
                self.config.save()
            self.refresh()
