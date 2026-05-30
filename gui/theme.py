# -*- coding: utf-8 -*-
"""
主题与设计令牌
集中管理颜色、字号、间距，避免硬编码散落各处
"""


class Color:
    PRIMARY = "#07C160"
    PRIMARY_HOVER = "#06ad56"
    PRIMARY_PRESSED = "#05964b"
    PRIMARY_DISABLED = "#a8e6c5"
    PRIMARY_BG = "#e6f7ed"

    SUCCESS = "#4ec9b0"
    WARNING = "#ffcc00"
    ERROR = "#ff4444"
    INFO = "#1976D2"

    TEXT_PRIMARY = "#333333"
    TEXT_SECONDARY = "#666666"
    TEXT_MUTED = "#999999"
    TEXT_DISABLED = "#bfbfbf"

    BG_APP = "#f5f5f5"
    BG_CARD = "#ffffff"
    BG_DARK = "#1e1e1e"
    BG_HOVER = "#f5f5f5"

    BORDER = "#e0e0e0"
    BORDER_INPUT = "#d9d9d9"
    BORDER_LIGHT = "#f0f0f0"


class FontSize:
    SMALL = 11
    BODY = 13
    SUBTITLE = 14
    TITLE = 16
    LARGE = 18


class Spacing:
    XS = 4
    SM = 6
    MD = 10
    LG = 16
    XL = 24


_scale = 1.0


def set_scale(scale: float):
    """全局界面缩放因子，影响字体大小"""
    global _scale
    _scale = max(0.8, min(2.0, scale))


def get_scale() -> float:
    return _scale


def fs(size: int) -> int:
    """带缩放的字号"""
    return max(8, int(size * _scale))
