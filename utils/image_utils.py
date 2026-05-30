# -*- coding: utf-8 -*-
"""
图像格式转换工具
提供 OpenCV BGR 与 Qt 图像之间的转换，以及等比缩放
"""

import cv2
import numpy as np
from PyQt6.QtGui import QImage, QPixmap


def cv_to_qimage(cv_img):
    """
    将 OpenCV BGR 图像转换为 Qt QImage (RGB888)

    参数:
        cv_img: numpy.ndarray, BGR 格式

    返回:
        QImage, RGB888 格式
    """
    if cv_img is None:
        return QImage()
    rgb = cv2.cvtColor(cv_img, cv2.COLOR_BGR2RGB)
    h, w, ch = rgb.shape
    bytes_per_line = ch * w
    return QImage(rgb.data, w, h, bytes_per_line, QImage.Format.Format_RGB888)


def cv_to_qpixmap(cv_img):
    """
    将 OpenCV BGR 图像转换为 Qt QPixmap

    参数:
        cv_img: numpy.ndarray, BGR 格式

    返回:
        QPixmap
    """
    qimg = cv_to_qimage(cv_img)
    return QPixmap.fromImage(qimg)


def resize_keep_ratio(img, target_w, target_h):
    """
    等比例缩放图像，保持长宽比，使其适应目标尺寸

    参数:
        img: numpy.ndarray，输入图像
        target_w: 目标宽度
        target_h: 目标高度

    返回:
        缩放后的图像，numpy.ndarray
    """
    h, w = img.shape[:2]
    scale = min(target_w / w, target_h / h)
    nw = int(w * scale)
    nh = int(h * scale)
    return cv2.resize(img, (nw, nh))
