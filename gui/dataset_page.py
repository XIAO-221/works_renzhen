# -*- coding: utf-8 -*-
"""
数据集可视化工具页面
支持 YOLO 格式数据集浏览、标注框叠加、统计分布
"""

import os

import cv2
import numpy as np
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QImage, QPixmap
from PyQt6.QtWidgets import (
    QWidget, QHBoxLayout, QVBoxLayout, QLabel, QPushButton,
    QListWidget, QListWidgetItem, QTableWidget, QTableWidgetItem,
    QFileDialog, QAbstractItemView, QMessageBox
)

from gui.theme import Color, FontSize


class DatasetPage(QWidget):
    """YOLO 格式数据集可视化页面"""

    # 默认类别映射（COCO 车辆子集）
    DEFAULT_CLASSES = {
        0: "car",
        1: "motorcycle",
        2: "bus",
        3: "truck",
    }

    def __init__(self, parent=None):
        super().__init__(parent)
        self.dataset_dir = ""
        self.image_files = []
        self.label_files = {}
        self.class_names = dict(self.DEFAULT_CLASSES)
        self._setup_ui()

    def _setup_ui(self):
        layout = QHBoxLayout(self)
        layout.setSpacing(12)
        layout.setContentsMargins(16, 16, 16, 16)

        # ---------- 左侧 ----------
        left = QWidget()
        left_layout = QVBoxLayout(left)
        left_layout.setContentsMargins(0, 0, 0, 0)
        left.setFixedWidth(300)

        # 标题
        title_label = QLabel("数据集浏览")
        title_label.setStyleSheet(
            f"font-size: {FontSize.TITLE}px; font-weight: bold; color: {Color.TEXT_PRIMARY};"
        )
        left_layout.addWidget(title_label)

        # 工具栏
        toolbar = QHBoxLayout()
        self.dir_btn = QPushButton("选择数据集")
        self.dir_btn.setObjectName("primary")
        self.dir_btn.clicked.connect(self._select_dataset)
        toolbar.addWidget(self.dir_btn)
        self.refresh_btn = QPushButton("刷新")
        self.refresh_btn.clicked.connect(self.refresh)
        toolbar.addWidget(self.refresh_btn)
        left_layout.addLayout(toolbar)

        # 统计
        self.stats_label = QLabel("图片: 0 | 有标注: 0")
        self.stats_label.setStyleSheet(
            f"font-weight: bold; font-size: {FontSize.BODY}px; color: {Color.PRIMARY};"
        )
        left_layout.addWidget(self.stats_label)

        # 文件列表
        self.file_list = QListWidget()
        left_layout.addWidget(self.file_list)

        # 类别统计表
        class_title = QLabel("类别分布")
        class_title.setStyleSheet(
            f"font-weight: bold; font-size: {FontSize.SUBTITLE}px; color: {Color.TEXT_PRIMARY};"
        )
        left_layout.addWidget(class_title)

        self.class_table = QTableWidget()
        self.class_table.setColumnCount(2)
        self.class_table.setHorizontalHeaderLabels(["类别", "数量"])
        self.class_table.setEditTriggers(
            QAbstractItemView.EditTrigger.NoEditTriggers
        )
        self.class_table.setMaximumHeight(150)
        left_layout.addWidget(self.class_table)

        layout.addWidget(left)

        # ---------- 右侧预览 ----------
        self.preview = QLabel()
        self.preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.preview.setMinimumHeight(400)
        self.preview.setStyleSheet(
            f"background-color: {Color.BG_DARK}; border-radius: 8px; color: {Color.TEXT_MUTED};"
        )
        layout.addWidget(self.preview, 1)

        self.file_list.itemClicked.connect(self._on_file_selected)

    def _select_dataset(self):
        path = QFileDialog.getExistingDirectory(self, "选择数据集根目录")
        if not path:
            return
        self.dataset_dir = path
        # 尝试读取 classes.txt / data.yaml
        self._load_class_names()
        self.refresh()

    def _load_class_names(self):
        """尝试从数据集目录加载类别名称"""
        # 1. 尝试 classes.txt
        classes_path = os.path.join(self.dataset_dir, "classes.txt")
        if os.path.exists(classes_path):
            try:
                with open(classes_path, "r", encoding="utf-8") as f:
                    names = [line.strip() for line in f if line.strip()]
                self.class_names = {i: name for i, name in enumerate(names)}
                return
            except Exception:
                pass
        # 2. 回退到默认
        self.class_names = dict(self.DEFAULT_CLASSES)

    def refresh(self):
        self.file_list.clear()
        self.image_files = []
        self.label_files = {}

        if not self.dataset_dir:
            self.stats_label.setText("请先选择数据集目录")
            self.stats_label.setStyleSheet(
                f"font-weight: bold; color: {Color.TEXT_MUTED};"
            )
            tip = QListWidgetItem("点击上方「选择数据集」按钮")
            tip.setFlags(tip.flags() & ~Qt.ItemFlag.ItemIsEnabled)
            tip.setForeground(Qt.GlobalColor.gray)
            self.file_list.addItem(tip)
            return

        self.stats_label.setStyleSheet(
            f"font-weight: bold; font-size: {FontSize.BODY}px; color: {Color.PRIMARY};"
        )

        images_dir = os.path.join(self.dataset_dir, "images")
        labels_dir = os.path.join(self.dataset_dir, "labels")

        if not os.path.isdir(images_dir):
            QMessageBox.warning(
                self, "提示",
                f"未找到 images 目录:\n{images_dir}\n请确认数据集为 YOLO 格式"
            )
            return

        # 递归扫描图片
        for root, _dirs, files in os.walk(images_dir):
            for f in files:
                if f.lower().endswith((".jpg", ".jpeg", ".png", ".bmp")):
                    rel = os.path.relpath(
                        os.path.join(root, f), images_dir
                    )
                    self.image_files.append(rel)
                    base = os.path.splitext(rel)[0] + ".txt"
                    lp = os.path.join(labels_dir, base)
                    self.label_files[rel] = lp if os.path.exists(lp) else None

        self.image_files.sort()
        for rel in self.image_files:
            item = QListWidgetItem(rel)
            if self.label_files.get(rel):
                item.setForeground(Qt.GlobalColor.darkGreen)
            else:
                item.setForeground(Qt.GlobalColor.gray)
            self.file_list.addItem(item)

        self._update_stats()

    def _update_stats(self):
        total = len(self.image_files)
        labeled = sum(
            1 for v in self.label_files.values() if v
        )
        self.stats_label.setText(f"图片: {total} | 有标注: {labeled}")

        # 类别统计
        class_counts = {}
        for lp in self.label_files.values():
            if not lp or not os.path.exists(lp):
                continue
            try:
                with open(lp, "r", encoding="utf-8") as f:
                    for line in f:
                        parts = line.strip().split()
                        if parts:
                            cls = int(parts[0])
                            class_counts[cls] = class_counts.get(cls, 0) + 1
            except Exception:
                continue

        self.class_table.setRowCount(len(class_counts))
        for row, (cls, count) in enumerate(sorted(class_counts.items())):
            name = self.class_names.get(cls, f"class_{cls}")
            self.class_table.setItem(row, 0, QTableWidgetItem(name))
            self.class_table.setItem(row, 1, QTableWidgetItem(str(count)))
        self.class_table.resizeColumnsToContents()

    def _on_file_selected(self, item: QListWidgetItem):
        rel = item.text()
        img_path = os.path.join(self.dataset_dir, "images", rel)
        if not os.path.exists(img_path):
            self.preview.setText("图片不存在")
            return

        img = cv2.imread(img_path)
        if img is None:
            self.preview.setText("无法读取图片")
            return

        h, w = img.shape[:2]
        label_path = self.label_files.get(rel)
        if label_path and os.path.exists(label_path):
            try:
                with open(label_path, "r", encoding="utf-8") as f:
                    for line in f:
                        parts = line.strip().split()
                        if len(parts) >= 5:
                            cls = int(parts[0])
                            cx, cy, bw, bh = map(float, parts[1:5])
                            x1 = int((cx - bw / 2) * w)
                            y1 = int((cy - bh / 2) * h)
                            x2 = int((cx + bw / 2) * w)
                            y2 = int((cy + bh / 2) * h)
                            colors = [
                                (0, 255, 0), (255, 0, 0),
                                (0, 0, 255), (255, 255, 0),
                            ]
                            color = colors[cls % len(colors)]
                            cv2.rectangle(img, (x1, y1), (x2, y2), color, 2)
                            name = self.class_names.get(
                                cls, f"class_{cls}"
                            )
                            cv2.putText(
                                img, name, (x1, max(y1 - 5, 15)),
                                cv2.FONT_HERSHEY_SIMPLEX, 0.6, color, 2
                            )
            except Exception as e:
                self.preview.setText(f"标注解析失败: {e}")
                return

        # BGR -> RGB -> QPixmap
        rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
        bytes_per_line = 3 * w
        qimg = QImage(
            rgb.data, w, h, bytes_per_line,
            QImage.Format.Format_RGB888
        )
        pixmap = QPixmap.fromImage(qimg)
        scaled = pixmap.scaled(
            self.preview.size(),
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.FastTransformation,
        )
        self.preview.setPixmap(scaled)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self.preview.pixmap() and not self.preview.pixmap().isNull():
            current = self.file_list.currentItem()
            if current:
                self._on_file_selected(current)
