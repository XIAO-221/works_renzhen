# -*- coding: utf-8 -*-
"""
数据报表页面
查看历史检测报告、日志、分析图表
"""

import csv
import os

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QPixmap
from PyQt6.QtWidgets import (
    QWidget, QHBoxLayout, QVBoxLayout, QListWidget, QListWidgetItem,
    QLabel, QPlainTextEdit, QTableWidget, QTableWidgetItem, QMessageBox,
    QAbstractItemView, QPushButton, QComboBox
)

from gui.theme import Color, FontSize


class ReportPage(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._project_dir = os.path.abspath(
            os.path.join(os.path.dirname(__file__), "..")
        )
        self._current_path = None
        self._setup_ui()
        self.refresh()

    def _setup_ui(self):
        layout = QHBoxLayout(self)
        layout.setSpacing(12)
        layout.setContentsMargins(16, 16, 16, 16)

        # ---------- 左侧文件列表 ----------
        left_layout = QVBoxLayout()
        left_layout.setSpacing(8)

        # 标题
        title_label = QLabel("历史报表")
        title_label.setStyleSheet(f"font-size: {FontSize.TITLE}px; font-weight: bold; color: {Color.TEXT_PRIMARY};")
        left_layout.addWidget(title_label)

        # 类型过滤
        filter_layout = QHBoxLayout()
        filter_layout.addWidget(QLabel("类型:"))
        self.filter_combo = QComboBox()
        self.filter_combo.addItems(["全部", "图片", "文本", "CSV"])
        self.filter_combo.currentTextChanged.connect(self.refresh)
        filter_layout.addWidget(self.filter_combo)
        left_layout.addLayout(filter_layout)

        self.file_list = QListWidget()
        left_layout.addWidget(self.file_list)

        # 左侧工具栏
        toolbar = QHBoxLayout()
        self.open_dir_btn = QPushButton("打开文件夹")
        self.del_btn = QPushButton("删除")
        self.refresh_btn = QPushButton("刷新")
        toolbar.addWidget(self.open_dir_btn)
        toolbar.addWidget(self.del_btn)
        toolbar.addStretch()
        toolbar.addWidget(self.refresh_btn)
        left_layout.addLayout(toolbar)

        left_widget = QWidget()
        left_widget.setLayout(left_layout)
        left_widget.setFixedWidth(280)
        layout.addWidget(left_widget)

        # ---------- 右侧预览区 ----------
        right_layout = QVBoxLayout()
        right_layout.setSpacing(8)

        self.preview_title = QLabel("请选择文件")
        self.preview_title.setStyleSheet(
            f"font-weight: bold; font-size: {FontSize.TITLE}px; color: {Color.TEXT_PRIMARY};"
        )
        right_layout.addWidget(self.preview_title)

        # 图片预览
        self.image_preview = QLabel()
        self.image_preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.image_preview.setMinimumHeight(300)
        self.image_preview.setStyleSheet(
            f"background-color: {Color.BG_DARK}; border-radius: 8px; color: {Color.TEXT_MUTED};"
        )
        right_layout.addWidget(self.image_preview, 1)

        # 文本预览
        self.text_preview = QPlainTextEdit()
        self.text_preview.setReadOnly(True)
        self.text_preview.setStyleSheet(f"""
            QPlainTextEdit {{
                background-color: {Color.BG_CARD};
                border: 1px solid {Color.BORDER};
                border-radius: 8px;
                padding: 8px;
                color: {Color.TEXT_PRIMARY};
                font-family: 'Consolas', 'Courier New', monospace;
                font-size: {FontSize.BODY}px;
            }}
        """)
        self.text_preview.hide()
        right_layout.addWidget(self.text_preview, 1)

        # CSV 表格预览
        self.csv_preview = QTableWidget()
        self.csv_preview.setEditTriggers(
            QAbstractItemView.EditTrigger.NoEditTriggers
        )
        self.csv_preview.setAlternatingRowColors(True)
        self.csv_preview.hide()
        right_layout.addWidget(self.csv_preview, 1)

        # 空状态提示
        self.empty_label = QLabel("暂无预览内容\n请在左侧选择文件")
        self.empty_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.empty_label.setStyleSheet(f"color: {Color.TEXT_MUTED}; font-size: {FontSize.SUBTITLE}px;")
        right_layout.addWidget(self.empty_label, 1)

        layout.addLayout(right_layout, 1)

        # ---------- 信号连接 ----------
        self.file_list.itemClicked.connect(self._on_file_selected)
        self.refresh_btn.clicked.connect(self.refresh)
        self.open_dir_btn.clicked.connect(self._open_current_dir)
        self.del_btn.clicked.connect(self._delete_current_file)

    def _report_dir(self):
        return os.path.join(self._project_dir, "report")

    def refresh(self):
        self.file_list.clear()
        filter_text = self.filter_combo.currentText()

        items = []

        # report 目录下的文件
        report_dir = self._report_dir()
        if os.path.isdir(report_dir):
            for name in os.listdir(report_dir):
                full = os.path.join(report_dir, name)
                if os.path.isdir(full):
                    continue
                if self._match_filter(name, filter_text):
                    items.append((os.path.getmtime(full), name, full))

        # 根目录下的日志文件
        for log_name in ["speed_estimation_log.csv", "speed_estimation_log.txt"]:
            log_path = os.path.join(self._project_dir, log_name)
            if os.path.exists(log_path) and self._match_filter(
                log_name, filter_text
            ):
                items.append((os.path.getmtime(log_path), log_name, log_path))

        # 按修改时间倒序
        items.sort(key=lambda x: x[0], reverse=True)

        for _, name, full in items:
            item = QListWidgetItem(name)
            item.setData(Qt.ItemDataRole.UserRole, full)
            ext = os.path.splitext(name)[1].lower()
            # 按文件类型着色
            if ext in (".png", ".jpg", ".jpeg", ".bmp"):
                item.setForeground(Qt.GlobalColor.darkGreen)
            elif ext == ".csv":
                item.setForeground(Qt.GlobalColor.darkBlue)
            elif ext == ".txt":
                item.setForeground(Qt.GlobalColor.darkGray)
            self.file_list.addItem(item)

        if not items:
            tip = QListWidgetItem("暂无报表文件")
            tip.setFlags(tip.flags() & ~Qt.ItemFlag.ItemIsEnabled)
            tip.setForeground(Qt.GlobalColor.gray)
            self.file_list.addItem(tip)

        # 尝试恢复上一次的选中状态
        if self._current_path:
            for i in range(self.file_list.count()):
                item = self.file_list.item(i)
                if item.data(Qt.ItemDataRole.UserRole) == self._current_path:
                    self.file_list.setCurrentItem(item)
                    self._on_file_selected(item)
                    break

    @staticmethod
    def _match_filter(name: str, filter_text: str) -> bool:
        if filter_text == "全部":
            return True
        ext = os.path.splitext(name)[1].lower()
        mapping = {
            "图片": (".png", ".jpg", ".jpeg", ".bmp", ".gif"),
            "文本": (".txt", ".md", ".log"),
            "CSV": (".csv",),
        }
        return ext in mapping.get(filter_text, ())

    def _on_file_selected(self, item: QListWidgetItem):
        path = item.data(Qt.ItemDataRole.UserRole)
        if not path or not os.path.exists(path):
            return
        self._current_path = path

        self.preview_title.setText(os.path.basename(path))
        ext = os.path.splitext(path)[1].lower()

        # 先隐藏所有预览组件
        self.image_preview.hide()
        self.text_preview.hide()
        self.csv_preview.hide()
        self.empty_label.hide()

        if ext in (".png", ".jpg", ".jpeg", ".bmp", ".gif"):
            self.image_preview.show()
            self._load_image(path)
        elif ext == ".csv":
            self.csv_preview.show()
            self._load_csv(path)
        elif ext in (".txt", ".md", ".log"):
            self.text_preview.show()
            self._load_text(path)
        else:
            # 未知类型尝试按文本读取
            self.text_preview.show()
            self._load_text(path, errors="ignore")

    def _load_image(self, path: str):
        pixmap = QPixmap(path)
        if pixmap.isNull():
            self.image_preview.setText("无法加载图片")
            return
        scaled = pixmap.scaled(
            self.image_preview.size(),
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.FastTransformation,
        )
        self.image_preview.setPixmap(scaled)

    def _load_text(self, path: str, errors="strict"):
        try:
            with open(path, "r", encoding="utf-8", errors=errors) as f:
                self.text_preview.setPlainText(f.read())
        except Exception as e:
            self.text_preview.setPlainText(f"读取失败: {e}")

    def _load_csv(self, path: str):
        try:
            with open(path, "r", encoding="utf-8", newline="") as f:
                reader = csv.reader(f)
                rows = list(reader)
            if not rows:
                self.csv_preview.setRowCount(0)
                self.csv_preview.setColumnCount(0)
                return

            # 安全刷新表格：先清空内容再设置行列
            self.csv_preview.clearContents()
            self.csv_preview.setRowCount(0)
            self.csv_preview.setColumnCount(len(rows[0]))
            self.csv_preview.setHorizontalHeaderLabels(rows[0])
            self.csv_preview.setRowCount(len(rows) - 1)

            for i, row in enumerate(rows[1:]):
                for j, val in enumerate(row):
                    self.csv_preview.setItem(i, j, QTableWidgetItem(val))
            self.csv_preview.resizeColumnsToContents()
        except Exception as e:
            self.csv_preview.clearContents()
            self.csv_preview.setRowCount(1)
            self.csv_preview.setColumnCount(1)
            self.csv_preview.setItem(0, 0, QTableWidgetItem(f"读取失败: {e}"))

    def _open_current_dir(self):
        path = self._current_path or self._report_dir()
        dir_path = (
            os.path.dirname(path) if os.path.isfile(path) else path
        )
        if os.path.isdir(dir_path):
            os.startfile(dir_path)

    def _delete_current_file(self):
        if not self._current_path or not os.path.exists(self._current_path):
            QMessageBox.warning(self, "提示", "请先选择要删除的文件")
            return
        reply = QMessageBox.question(
            self,
            "确认删除",
            f"确定删除该文件吗？\n{os.path.basename(self._current_path)}",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if reply == QMessageBox.StandardButton.Yes:
            try:
                os.remove(self._current_path)
                self._current_path = None
                self.refresh()
                self._reset_preview()
            except Exception as e:
                QMessageBox.critical(self, "错误", f"删除失败: {e}")

    def _reset_preview(self):
        """重置右侧预览区到空状态"""
        self.image_preview.hide()
        self.text_preview.hide()
        self.csv_preview.hide()
        self.empty_label.show()
        self.preview_title.setText("请选择文件")

    def resizeEvent(self, event):
        super().resizeEvent(event)
        # 仅对图片预览进行重缩放
        if self.image_preview.isVisible() and self._current_path:
            self._load_image(self._current_path)
