# -*- coding: utf-8 -*-
"""
=========================================================
交通监控图像 / 视频增强系统（PyQt6 + 微信风格 QSS）
=========================================================
"""

import warnings
warnings.filterwarnings("ignore", category=UserWarning, module="deep_sort_realtime")

import ctypes
import os
import sys

from PyQt6.QtGui import QIcon
from PyQt6.QtWidgets import QApplication

from gui.styles import WECHAT_STYLE
from gui.main_window import MainWindow


def main():
    # Windows 任务栏图标修正
    if sys.platform == "win32":
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(
            "traffic.enhance.app"
        )

    app = QApplication(sys.argv)
    app.setStyleSheet(WECHAT_STYLE)
    icon_path = "mydog.png"
    if os.path.exists(icon_path):
        app.setWindowIcon(QIcon(icon_path))

    window = MainWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
