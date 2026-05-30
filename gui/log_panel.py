# -*- coding: utf-8 -*-
"""
日志面板组件
底部可折叠的实时日志显示区，支持彩色分级和自动滚动
"""

import logging

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor, QTextCharFormat, QTextCursor
from PyQt6.QtWidgets import QPlainTextEdit, QVBoxLayout, QWidget


class QtLogHandler(logging.Handler):
    """将 Python 标准日志输出桥接到 Qt 日志面板"""

    def __init__(self, log_panel, level=logging.NOTSET):
        super().__init__(level)
        self.log_panel = log_panel

    def emit(self, record):
        msg = self.format(record)
        level = record.levelname
        if level == "DEBUG":
            self.log_panel.append_debug(msg)
        elif level == "WARNING":
            self.log_panel.append_warning(msg)
        elif level == "ERROR" or level == "CRITICAL":
            self.log_panel.append_error(msg)
        else:
            self.log_panel.append_info(msg)


class LogPanel(QWidget):
    """实时日志面板"""

    def __init__(self, parent=None, max_blocks=500):
        super().__init__(parent)
        self._max_blocks = max_blocks
        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(4, 4, 4, 4)

        self.text_edit = QPlainTextEdit(self)
        self.text_edit.setReadOnly(True)
        self.text_edit.setMaximumBlockCount(self._max_blocks)
        self.text_edit.setStyleSheet("""
            QPlainTextEdit {
                background-color: #1e1e1e;
                color: #d4d4d4;
                font-family: Consolas, "Courier New", monospace;
                font-size: 12px;
                border: none;
            }
        """)
        layout.addWidget(self.text_edit)

        # 预定义格式
        self._formats = {
            "INFO": self._make_format("#d4d4d4"),
            "DEBUG": self._make_format("#858585"),
            "WARNING": self._make_format("#ffcc00"),
            "ERROR": self._make_format("#ff4444"),
            "SUCCESS": self._make_format("#4ec9b0"),
        }

    @staticmethod
    def _make_format(color_hex):
        fmt = QTextCharFormat()
        fmt.setForeground(QColor(color_hex))
        return fmt

    def append(self, text: str, level: str = "INFO"):
        """追加一行日志，level 可选 INFO/DEBUG/WARNING/ERROR/SUCCESS"""
        fmt = self._formats.get(level, self._formats["INFO"])
        cursor = self.text_edit.textCursor()
        cursor.movePosition(QTextCursor.MoveOperation.End)
        cursor.setCharFormat(fmt)
        cursor.insertText(text + "\n")
        self.text_edit.setTextCursor(cursor)
        self.text_edit.ensureCursorVisible()

    def append_info(self, text: str):
        self.append(text, "INFO")

    def append_debug(self, text: str):
        self.append(text, "DEBUG")

    def append_warning(self, text: str):
        self.append(text, "WARNING")

    def append_error(self, text: str):
        self.append(text, "ERROR")

    def append_success(self, text: str):
        self.append(text, "SUCCESS")

    def get_handler(self, level=logging.INFO):
        """返回一个已配置好的 QtLogHandler，可直接添加到 logging.getLogger()"""
        handler = QtLogHandler(self, level=level)
        handler.setFormatter(logging.Formatter("%(asctime)s - %(levelname)s - %(message)s", "%H:%M:%S"))
        return handler

    def clear(self):
        self.text_edit.clear()
