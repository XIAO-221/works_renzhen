# -*- coding: utf-8 -*-
"""
友好的错误对话框
显示用户可读的错误标题 + 可展开的技术详情 + 复制按钮
"""

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QTextEdit, QApplication, QDialogButtonBox
)
from PyQt6.QtGui import QIcon

from gui.theme import Color


class FriendlyErrorDialog(QDialog):
    """用户友好的错误对话框"""

    def __init__(self, title: str, message: str, details: str = None, parent=None):
        super().__init__(parent)
        self.setWindowTitle("错误")
        self.setMinimumWidth(480)
        self._details = details or message
        self._setup_ui(title, message)

    def _setup_ui(self, title: str, message: str):
        layout = QVBoxLayout(self)
        layout.setSpacing(16)

        # 标题行（图标 + 文字）
        title_layout = QHBoxLayout()
        icon_label = QLabel("⚠️")
        icon_label.setStyleSheet(f"font-size: 32px; color: {Color.ERROR};")
        title_layout.addWidget(icon_label)

        title_label = QLabel(title)
        title_label.setStyleSheet(f"font-size: 16px; font-weight: bold; color: {Color.ERROR};")
        title_label.setWordWrap(True)
        title_layout.addWidget(title_label, 1)
        layout.addLayout(title_layout)

        # 用户可读描述
        msg_label = QLabel(message)
        msg_label.setStyleSheet(f"color: {Color.TEXT_PRIMARY}; font-size: 13px;")
        msg_label.setWordWrap(True)
        layout.addWidget(msg_label)

        # 详情区（可展开）
        self.details_widget = QTextEdit()
        self.details_widget.setReadOnly(True)
        self.details_widget.setPlainText(self._details)
        self.details_widget.setMaximumHeight(150)
        self.details_widget.setStyleSheet(f"""
            QTextEdit {{
                background-color: {Color.BG_HOVER};
                border: 1px solid {Color.BORDER};
                border-radius: 4px;
                font-family: 'Consolas', 'Courier New', monospace;
                font-size: 11px;
                color: {Color.TEXT_SECONDARY};
            }}
        """)
        self.details_widget.hide()
        layout.addWidget(self.details_widget)

        # 按钮行
        btn_layout = QHBoxLayout()
        self.toggle_details_btn = QPushButton("显示详情 ▼")
        self.toggle_details_btn.clicked.connect(self._toggle_details)
        btn_layout.addWidget(self.toggle_details_btn)

        self.copy_btn = QPushButton("复制错误信息")
        self.copy_btn.clicked.connect(self._copy_details)
        btn_layout.addWidget(self.copy_btn)

        btn_layout.addStretch()

        close_btn = QPushButton("关闭")
        close_btn.setObjectName("primary")
        close_btn.clicked.connect(self.accept)
        btn_layout.addWidget(close_btn)

        layout.addLayout(btn_layout)

    def _toggle_details(self):
        visible = self.details_widget.isVisible()
        self.details_widget.setVisible(not visible)
        self.toggle_details_btn.setText("隐藏详情 ▲" if not visible else "显示详情 ▼")
        self.adjustSize()

    def _copy_details(self):
        QApplication.clipboard().setText(self._details)
        self.copy_btn.setText("✓ 已复制")
        # 2 秒后恢复
        from PyQt6.QtCore import QTimer
        QTimer.singleShot(2000, lambda: self.copy_btn.setText("复制错误信息"))


def show_error(title: str, message: str, details: str = None, parent=None):
    """快捷函数：显示友好错误对话框"""
    dlg = FriendlyErrorDialog(title, message, details, parent)
    dlg.exec()
