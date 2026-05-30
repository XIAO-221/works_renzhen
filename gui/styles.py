# -*- coding: utf-8 -*-
"""
微信现代化风格 QSS 样式表
通过 design tokens 生成，支持运行时缩放
"""

from gui.theme import Color, FontSize, fs


def build_stylesheet() -> str:
    """根据当前缩放和主题 token 生成 QSS"""
    return f"""
/* 全局 */
QWidget {{
    font-family: "微软雅黑", "Microsoft YaHei", sans-serif;
    font-size: {fs(FontSize.BODY)}px;
    color: {Color.TEXT_PRIMARY};
}}

QMainWindow {{
    background-color: {Color.BG_APP};
}}

/* 卡片式分组框 */
QGroupBox {{
    background-color: {Color.BG_CARD};
    border: 1px solid {Color.BORDER};
    border-radius: 10px;
    margin-top: 8px;
    padding-top: 12px;
    padding-bottom: 12px;
    padding-left: 16px;
    padding-right: 16px;
}}

QGroupBox::title {{
    subcontrol-origin: margin;
    left: 12px;
    padding: 0 6px;
    color: {Color.TEXT_PRIMARY};
    font-weight: bold;
    font-size: {fs(FontSize.SUBTITLE)}px;
}}

/* 按钮 */
QPushButton {{
    background-color: {Color.BG_CARD};
    border: 1px solid {Color.BORDER_INPUT};
    border-radius: 6px;
    padding: 8px 16px;
    min-height: 20px;
    color: {Color.TEXT_PRIMARY};
}}

QPushButton:hover {{
    background-color: {Color.BG_HOVER};
    border-color: {Color.PRIMARY};
    color: {Color.PRIMARY};
}}

QPushButton:pressed {{
    background-color: {Color.PRIMARY_BG};
}}

QPushButton:disabled {{
    background-color: {Color.BG_HOVER};
    border-color: {Color.BORDER_INPUT};
    color: {Color.TEXT_DISABLED};
}}

/* 主按钮（强调色） */
QPushButton#primary {{
    background-color: {Color.PRIMARY};
    border: none;
    color: {Color.BG_CARD};
    font-weight: bold;
}}

QPushButton#primary:hover {{
    background-color: {Color.PRIMARY_HOVER};
    color: {Color.BG_CARD};
}}

QPushButton#primary:pressed {{
    background-color: {Color.PRIMARY_PRESSED};
}}

QPushButton#primary:disabled {{
    background-color: {Color.PRIMARY_DISABLED};
    color: {Color.BG_CARD};
}}

/* 导航按钮 */
QPushButton#nav {{
    background-color: transparent;
    border: none;
    border-left: 4px solid transparent;
    border-radius: 0;
    padding: 10px 12px;
    text-align: left;
    color: {Color.TEXT_PRIMARY};
}}

QPushButton#nav:hover {{
    background-color: {Color.BG_HOVER};
    color: {Color.PRIMARY};
}}

QPushButton#nav:checked, QPushButton#navActive {{
    background-color: {Color.PRIMARY_BG};
    border-left: 4px solid {Color.PRIMARY};
    color: {Color.PRIMARY};
    font-weight: bold;
}}

/* 下拉框 */
QComboBox {{
    background-color: {Color.BG_CARD};
    border: 1px solid {Color.BORDER_INPUT};
    border-radius: 6px;
    padding: 6px 10px;
    min-height: 20px;
}}

QComboBox:hover {{
    border-color: {Color.PRIMARY};
}}

QComboBox::drop-down {{
    border: none;
    width: 24px;
}}

QComboBox QAbstractItemView {{
    background-color: {Color.BG_CARD};
    border: 1px solid {Color.BORDER};
    border-radius: 6px;
    selection-background-color: {Color.PRIMARY_BG};
    selection-color: {Color.PRIMARY};
}}

/* 输入框 */
QLineEdit {{
    background-color: {Color.BG_CARD};
    border: 1px solid {Color.BORDER_INPUT};
    border-radius: 6px;
    padding: 6px 10px;
    min-height: 20px;
}}

QLineEdit:focus {{
    border-color: {Color.PRIMARY};
}}

/* 滑块 */
QSlider::groove:horizontal {{
    height: 6px;
    background: {Color.BORDER};
    border-radius: 3px;
}}

QSlider::sub-page:horizontal {{
    background: {Color.PRIMARY};
    border-radius: 3px;
}}

QSlider::handle:horizontal {{
    width: 18px;
    height: 18px;
    margin: -6px 0;
    background: {Color.PRIMARY};
    border-radius: 9px;
    border: 2px solid {Color.BG_CARD};
}}

QSlider::handle:horizontal:hover {{
    background: {Color.PRIMARY_HOVER};
}}

/* 数字输入框 */
QDoubleSpinBox, QSpinBox {{
    background-color: {Color.BG_CARD};
    border: 1px solid {Color.BORDER_INPUT};
    border-radius: 6px;
    padding: 6px;
    min-height: 20px;
}}

QDoubleSpinBox:focus, QSpinBox:focus {{
    border-color: {Color.PRIMARY};
}}

/* 进度条 */
QProgressBar {{
    border: none;
    border-radius: 4px;
    background-color: {Color.BORDER};
    text-align: center;
    color: {Color.TEXT_PRIMARY};
    font-size: {fs(FontSize.SMALL)}px;
    height: 16px;
}}

QProgressBar::chunk {{
    background-color: {Color.PRIMARY};
    border-radius: 4px;
}}

/* 标签 */
QLabel {{
    color: {Color.TEXT_PRIMARY};
}}

/* 状态标签 */
QLabel#statusReady {{ color: {Color.INFO}; }}
QLabel#statusBusy {{ color: {Color.WARNING}; font-weight: bold; }}
QLabel#statusError {{ color: {Color.ERROR}; font-weight: bold; }}
QLabel#statusOk {{ color: {Color.PRIMARY}; font-weight: bold; }}

QLabel#metricGood {{ color: {Color.PRIMARY}; font-weight: bold; }}
QLabel#metricWarn {{ color: {Color.WARNING}; font-weight: bold; }}
QLabel#metricBad {{ color: {Color.ERROR}; font-weight: bold; }}

/* 菜单栏 */
QMenuBar {{
    background-color: {Color.BG_CARD};
    border-bottom: 1px solid {Color.BORDER};
}}

QMenuBar::item:selected {{
    background-color: {Color.PRIMARY_BG};
    color: {Color.PRIMARY};
    border-radius: 4px;
}}

QMenu {{
    background-color: {Color.BG_CARD};
    border: 1px solid {Color.BORDER};
    border-radius: 6px;
    padding: 6px;
}}

QMenu::item:selected {{
    background-color: {Color.PRIMARY_BG};
    color: {Color.PRIMARY};
    border-radius: 4px;
}}

/* 状态栏 */
QStatusBar {{
    background-color: {Color.BG_CARD};
    border-top: 1px solid {Color.BORDER};
}}

/* Tab */
QTabWidget::pane {{
    border: 1px solid {Color.BORDER};
    border-radius: 8px;
    background: {Color.BG_CARD};
    top: -1px;
}}

QTabBar::tab {{
    background: transparent;
    color: {Color.TEXT_SECONDARY};
    padding: 8px 18px;
    border: 1px solid transparent;
    border-top-left-radius: 6px;
    border-top-right-radius: 6px;
}}

QTabBar::tab:selected {{
    background: {Color.BG_CARD};
    color: {Color.PRIMARY};
    font-weight: bold;
    border-color: {Color.BORDER};
    border-bottom-color: {Color.BG_CARD};
}}

QTabBar::tab:hover:!selected {{
    color: {Color.PRIMARY};
}}

/* Dock 标题 */
QDockWidget::title {{
    background-color: {Color.BG_CARD};
    padding: 8px;
    border-bottom: 1px solid {Color.BORDER};
}}

QDockWidget::close-button, QDockWidget::float-button {{
    background-color: transparent;
    border-radius: 4px;
    padding: 2px;
}}

QDockWidget::close-button:hover, QDockWidget::float-button:hover {{
    background-color: {Color.PRIMARY_BG};
}}

/* 表格 */
QTableWidget, QTableView {{
    background-color: {Color.BG_CARD};
    border: 1px solid {Color.BORDER};
    border-radius: 8px;
    gridline-color: {Color.BORDER_LIGHT};
}}

QTableWidget::item:selected, QTableView::item:selected {{
    background-color: {Color.PRIMARY_BG};
    color: {Color.PRIMARY};
}}

QHeaderView::section {{
    background-color: #fafafa;
    border: none;
    border-bottom: 1px solid {Color.BORDER};
    padding: 8px;
    font-weight: bold;
}}

/* 列表 */
QListWidget {{
    background-color: {Color.BG_CARD};
    border: 1px solid {Color.BORDER};
    border-radius: 6px;
}}

QListWidget::item {{
    padding: 4px 6px;
}}

QListWidget::item:selected {{
    background-color: {Color.PRIMARY_BG};
    color: {Color.PRIMARY};
}}

/* 滚动条 */
QScrollBar:vertical {{
    background-color: transparent;
    width: 8px;
    border-radius: 4px;
}}

QScrollBar::handle:vertical {{
    background-color: #c0c0c0;
    border-radius: 4px;
    min-height: 30px;
}}

QScrollBar::handle:vertical:hover {{
    background-color: #a0a0a0;
}}

QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
    height: 0px;
}}
"""


# 兼容旧引用：模块加载时构建一次默认样式
WECHAT_STYLE = build_stylesheet()
