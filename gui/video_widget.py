# -*- coding: utf-8 -*-
"""
视频预览组件
支持等比缩放显示、检测线叠加、鼠标交互设置检测线位置、欢迎页
"""

import os
import time

import numpy as np
from PyQt6.QtCore import pyqtSignal, Qt, QRect, QTimer, QPropertyAnimation, QEasingCurve, pyqtProperty, QPoint, QEvent
from PyQt6.QtGui import QPainter, QPixmap, QColor, QPen, QFont, QBrush, QFontMetrics, QPainterPath, QAction, QIcon
from PyQt6.QtWidgets import QWidget, QPushButton, QVBoxLayout, QHBoxLayout, QLabel, QSizePolicy, QApplication, QToolTip

from utils.image_utils import cv_to_qpixmap
from gui.theme import Color, FontSize


class LoadingOverlay(QWidget):
    """视频区域加载蒙层（半透明 + 居中提示 + 动画圆点）"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._text = "加载中..."
        self._dot_count = 0
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, False)
        self.setStyleSheet("background: transparent;")

        # 动画定时器（圆点闪烁）
        self._anim_timer = QTimer(self)
        self._anim_timer.timeout.connect(self._tick)
        self._anim_timer.setInterval(500)

        # 淡入动画
        self._fade_anim = QPropertyAnimation(self, b"windowOpacity", self)
        self._fade_anim.setDuration(200)
        self._fade_anim.setStartValue(0.0)
        self._fade_anim.setEndValue(1.0)

        self.hide()

    def _tick(self):
        self._dot_count = (self._dot_count + 1) % 4
        self.update()

    def show_loading(self, text: str = "加载中..."):
        """显示蒙层"""
        self._text = text
        self._dot_count = 0
        self.setVisible(True)
        self.raise_()
        self.resize(self.parent().size() if self.parent() else self.size())
        self._fade_anim.stop()
        self._fade_anim.setDirection(QPropertyAnimation.Direction.Forward)
        self._fade_anim.start()
        self._anim_timer.start()
        self.update()

    def hide_loading(self):
        """隐藏蒙层"""
        self._anim_timer.stop()
        self._fade_anim.stop()
        self.hide()

    def set_text(self, text: str):
        self._text = text
        self.update()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.update()

    def paintEvent(self, event):
        if not self.isVisible():
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        # 半透明黑色背景
        painter.fillRect(self.rect(), QColor(30, 30, 30, 200))

        # 圆角矩形卡片
        card_w, card_h = 280, 100
        cx = (self.width() - card_w) // 2
        cy = (self.height() - card_h) // 2
        path = QPainterPath()
        path.addRoundedRect(cx, cy, card_w, card_h, 12, 12)
        painter.fillPath(path, QColor(0, 0, 0, 180))

        # 加载文字
        dots = "." * self._dot_count
        display_text = f"{self._text}{dots}"
        font = QFont("微软雅黑", 15)
        painter.setFont(font)
        painter.setPen(QColor(255, 255, 255))
        fm = QFontMetrics(font)
        text_w = fm.horizontalAdvance(display_text)
        text_x = (self.width() - text_w) // 2
        text_y = cy + card_h // 2 + 6
        painter.drawText(text_x, text_y, display_text)

        # 小提示
        hint_font = QFont("微软雅黑", 10)
        painter.setFont(hint_font)
        painter.setPen(QColor(180, 180, 180))
        hint = "请稍候..."
        hfm = QFontMetrics(hint_font)
        hint_w = hfm.horizontalAdvance(hint)
        painter.drawText((self.width() - hint_w) // 2, text_y + 28, hint)


class VideoWidget(QWidget):
    """OpenCV BGR 帧的 Qt 预览组件"""

    line_changed = pyqtSignal(float)  # 检测线比例变化 (0.0 ~ 1.0)
    add_file_clicked = pyqtSignal()
    open_camera_clicked = pyqtSignal()
    screenshot_taken = pyqtSignal(str)  # 截图保存路径
    fullscreen_toggled = pyqtSignal(bool)  # 全屏状态

    def __init__(self, parent=None):
        super().__init__(parent)
        self._pixmap = QPixmap()
        self._orig_size = (0, 0)  # (width, height)
        self._line_ratio = 0.5
        self._show_line = True
        self._welcome_mode = True  # 初始显示欢迎页
        self._loading_overlay = LoadingOverlay(self)
        self._is_fullscreen = False
        self._compare_mode = False      # Before/After 对比模式
        self._original_pixmap = QPixmap()  # 保存原始帧用于对比
        self._detections = []           # 检测目标列表 [{bbox, label, track_id, speed}]
        self._hovered_detection = None  # 当前悬停的目标索引
        self._screenshot_dir = os.path.join(
            os.path.dirname(os.path.dirname(__file__)), "screenshots"
        )
        os.makedirs(self._screenshot_dir, exist_ok=True)
        self.setMouseTracking(True)     # 启用鼠标追踪以支持悬停检测
        self.setMinimumSize(640, 360)
        self.setStyleSheet(f"background-color: {Color.BG_DARK};")
        self._setup_welcome_ui()
        self._setup_floating_toolbar()
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.customContextMenuRequested.connect(self._show_context_menu)

    def _setup_floating_toolbar(self):
        """右上角浮动工具栏（截图、全屏）"""
        self._toolbar = QWidget(self)
        self._toolbar.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, False)
        self._toolbar.setStyleSheet("background: transparent;")
        toolbar_layout = QHBoxLayout(self._toolbar)
        toolbar_layout.setContentsMargins(0, 0, 0, 0)
        toolbar_layout.setSpacing(4)

        self._btn_screenshot = QPushButton("📷")
        self._btn_screenshot.setFixedSize(32, 32)
        self._btn_screenshot.setToolTip("截图 (Ctrl+S)")
        self._btn_screenshot.setStyleSheet("""
            QPushButton {
                background-color: rgba(0, 0, 0, 150);
                border: 1px solid rgba(255, 255, 255, 50);
                border-radius: 4px;
                font-size: 14px;
                color: white;
            }
            QPushButton:hover {
                background-color: rgba(0, 0, 0, 200);
                border-color: rgba(255, 255, 255, 100);
            }
        """)
        self._btn_screenshot.clicked.connect(self.take_screenshot)
        toolbar_layout.addWidget(self._btn_screenshot)

        self._btn_fullscreen = QPushButton("⛶")
        self._btn_fullscreen.setFixedSize(32, 32)
        self._btn_fullscreen.setToolTip("全屏 (双击画面)")
        self._btn_fullscreen.setStyleSheet("""
            QPushButton {
                background-color: rgba(0, 0, 0, 150);
                border: 1px solid rgba(255, 255, 255, 50);
                border-radius: 4px;
                font-size: 14px;
                color: white;
            }
            QPushButton:hover {
                background-color: rgba(0, 0, 0, 200);
                border-color: rgba(255, 255, 255, 100);
            }
        """)
        self._btn_fullscreen.clicked.connect(self._toggle_fullscreen)
        toolbar_layout.addWidget(self._btn_fullscreen)

        self._btn_compare = QPushButton("⇔")
        self._btn_compare.setFixedSize(32, 32)
        self._btn_compare.setToolTip("Before/After 对比")
        self._btn_compare.setCheckable(True)
        self._btn_compare.setStyleSheet("""
            QPushButton {
                background-color: rgba(0, 0, 0, 150);
                border: 1px solid rgba(255, 255, 255, 50);
                border-radius: 4px;
                font-size: 14px;
                color: white;
            }
            QPushButton:hover {
                background-color: rgba(0, 0, 0, 200);
                border-color: rgba(255, 255, 255, 100);
            }
            QPushButton:checked {
                background-color: rgba(7, 193, 96, 180);
                border-color: rgba(7, 193, 96, 255);
            }
        """)
        self._btn_compare.clicked.connect(self._toggle_compare)
        toolbar_layout.addWidget(self._btn_compare)

        self._toolbar_adjust()
        self._toolbar.hide()

    def _toolbar_adjust(self):
        """将工具栏定位到右上角"""
        self._toolbar.move(self.width() - 126, 8)
        self._toolbar.resize(120, 36)

    def _show_context_menu(self, pos):
        """右键菜单"""
        if self._pixmap.isNull():
            return
        menu = QWidget()
        # Use a simple approach with QActions
        from PyQt6.QtWidgets import QMenu as QContextMenu
        ctx = QContextMenu(self)
        act_screenshot = ctx.addAction("📷 截图")
        act_screenshot.triggered.connect(self.take_screenshot)
        ctx.addSeparator()
        if self._is_fullscreen:
            act_fs = ctx.addAction("⛶ 退出全屏")
        else:
            act_fs = ctx.addAction("⛶ 全屏")
        act_fs.triggered.connect(self._toggle_fullscreen)
        ctx.exec(self.mapToGlobal(pos))

    def set_frame(self, cv_img: np.ndarray):
        """传入 OpenCV BGR 帧，更新显示"""
        if cv_img is None:
            return
        # 首次设置帧时保存为原始帧（用于对比）
        if self._pixmap.isNull():
            self._original_pixmap = cv_to_qpixmap(cv_img)
        self._orig_size = (cv_img.shape[1], cv_img.shape[0])
        self._pixmap = cv_to_qpixmap(cv_img)
        self._welcome_mode = False
        self.welcome_widget.hide()
        self._loading_overlay.hide_loading()
        self.update()

    def set_original_frame(self, cv_img: np.ndarray):
        """显式设置原始帧（用于对比模式）"""
        if cv_img is not None:
            self._original_pixmap = cv_to_qpixmap(cv_img)
            if self._pixmap.isNull():
                self._orig_size = (cv_img.shape[1], cv_img.shape[0])

    def _toggle_compare(self):
        """切换 Before/After 对比模式"""
        self._compare_mode = self._btn_compare.isChecked()
        self.update()

    def set_compare_mode(self, enabled: bool):
        """外部控制对比模式"""
        self._compare_mode = enabled
        self._btn_compare.setChecked(enabled)
        self.update()

    def is_compare_mode(self) -> bool:
        return self._compare_mode

    def update_detections(self, detections: list):
        """更新当前帧的检测目标列表
        detections: [{bbox: (x1, y1, x2, y2), label: str, track_id: int, speed: float}]
        """
        self._detections = detections or []

    def _get_detection_at_pos(self, pos) -> dict:
        """获取鼠标位置下的检测目标"""
        if not self._detections or self._orig_size[0] == 0:
            return None
        _, _, scaled_w, scaled_h, scale = self._compute_display_rect()
        if scale <= 0:
            return None

        mx, my = pos.x(), pos.y()
        x, y, _, _, _ = self._compute_display_rect()

        # 转回原始图像坐标
        img_x = (mx - x) / scale
        img_y = (my - y) / scale

        for det in self._detections:
            bx1, by1, bx2, by2 = det["bbox"]
            if bx1 <= img_x <= bx2 and by1 <= img_y <= by2:
                return det
        return None

    def mouseMoveEvent(self, event):
        """鼠标移动时检测是否悬停在目标上"""
        if not self._pixmap.isNull() and self._detections:
            det = self._get_detection_at_pos(event.pos())
            if det:
                lines = []
                if "track_id" in det:
                    lines.append(f"ID: {det['track_id']}")
                if "label" in det:
                    lines.append(f"类型: {det['label']}")
                if "speed" in det and det["speed"] is not None:
                    lines.append(f"速度: {det['speed']:.1f} km/h")
                if "conf" in det:
                    lines.append(f"置信度: {det['conf']:.2f}")
                self.setToolTip("\n".join(lines))
            else:
                self.setToolTip("")
        super().mouseMoveEvent(event)

    def take_screenshot(self):
        """保存当前帧截图"""
        if self._pixmap.isNull():
            return
        timestamp = time.strftime("%Y%m%d_%H%M%S")
        filename = f"screenshot_{timestamp}.png"
        filepath = os.path.join(self._screenshot_dir, filename)
        saved = self._pixmap.save(filepath)
        if saved:
            self.screenshot_taken.emit(filepath)
            # 短暂闪烁反馈
            QToolTip.showText(
                self.mapToGlobal(QPoint(self.width() // 2 - 60, 20)),
                f"✓ 已保存截图",
                self, QRect(), 1500
            )
        return filepath if saved else None

    def _toggle_fullscreen(self):
        """切换全屏模式"""
        self._is_fullscreen = not self._is_fullscreen
        if self._is_fullscreen:
            self._toolbar.hide()
            self._btn_fullscreen.setText("✕")
            self._btn_fullscreen.setToolTip("退出全屏 (Esc)")
        else:
            self._btn_fullscreen.setText("⛶")
            self._btn_fullscreen.setToolTip("全屏 (双击画面)")
        self.fullscreen_toggled.emit(self._is_fullscreen)

    def is_fullscreen(self) -> bool:
        return self._is_fullscreen

    def _setup_welcome_ui(self):
        """构建欢迎页 UI（仅在空状态显示）"""
        # 容器 widget
        self.welcome_widget = QWidget(self)
        self.welcome_widget.setStyleSheet(f"background-color: {Color.BG_DARK};")
        layout = QVBoxLayout(self.welcome_widget)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.setSpacing(24)

        # 图标占位（用文字模拟，实际可换成 SVG/图片）
        icon_label = QLabel("📹")
        icon_label.setStyleSheet(f"font-size: 72px; color: {Color.TEXT_MUTED};")
        icon_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(icon_label)

        # 提示文字
        hint = QLabel("开始使用智能交通图像增强系统")
        hint.setStyleSheet(f"color: {Color.TEXT_SECONDARY}; font-size: 16px; font-weight: bold;")
        hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(hint)

        sub_hint = QLabel("选择文件或启动摄像头开始处理")
        sub_hint.setStyleSheet(f"color: {Color.TEXT_MUTED}; font-size: 13px;")
        sub_hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(sub_hint)

        # 两个大入口按钮
        self.btn_add_file = QPushButton("📁  添加文件")
        self.btn_add_file.setObjectName("primary")
        self.btn_add_file.setMinimumHeight(48)
        self.btn_add_file.setMinimumWidth(200)
        self.btn_add_file.clicked.connect(self.add_file_clicked.emit)
        layout.addWidget(self.btn_add_file, alignment=Qt.AlignmentFlag.AlignCenter)

        self.btn_camera = QPushButton("📷  启动摄像头")
        self.btn_camera.setMinimumHeight(48)
        self.btn_camera.setMinimumWidth(200)
        self.btn_camera.clicked.connect(self.open_camera_clicked.emit)
        layout.addWidget(self.btn_camera, alignment=Qt.AlignmentFlag.AlignCenter)

        self.welcome_widget.hide()

    def set_welcome_mode(self, enabled: bool):
        """手动切换欢迎模式（清空画面时调用）"""
        self._welcome_mode = enabled
        if enabled:
            self._pixmap = QPixmap()
            self._orig_size = (0, 0)
            self.welcome_widget.show()
            self._loading_overlay.hide_loading()
        else:
            self.welcome_widget.hide()
        self.update()

    def show_loading(self, text: str = "加载中..."):
        """显示加载蒙层，覆盖在视频区域上方"""
        self._welcome_mode = False
        self.welcome_widget.hide()
        self._loading_overlay.show_loading(text)
        self.update()

    def hide_loading(self):
        """隐藏加载蒙层"""
        self._loading_overlay.hide_loading()
        self.update()

    def set_line_ratio(self, ratio: float):
        """设置检测线垂直位置比例 (0.0 ~ 1.0)"""
        self._line_ratio = max(0.0, min(1.0, ratio))
        self.update()

    def set_show_line(self, show: bool):
        """是否显示检测线"""
        self._show_line = show
        self.update()

    def _compute_display_rect(self):
        """
        计算图像在控件中的实际显示区域
        返回 (x, y, scaled_w, scaled_h, scale)
        """
        if self._pixmap.isNull() or self._orig_size[0] == 0:
            return 0, 0, self.width(), self.height(), 1.0

        orig_w, orig_h = self._orig_size
        widget_w, widget_h = self.width(), self.height()
        scale = min(widget_w / orig_w, widget_h / orig_h)
        scaled_w = int(orig_w * scale)
        scaled_h = int(orig_h * scale)
        x = (widget_w - scaled_w) // 2
        y = (widget_h - scaled_h) // 2
        return x, y, scaled_w, scaled_h, scale

    def resizeEvent(self, event):
        super().resizeEvent(event)
        # 欢迎页居中
        if self._welcome_mode and self.welcome_widget:
            w, h = self.width(), self.height()
            ww, wh = 400, 400
            self.welcome_widget.setGeometry((w - ww) // 2, (h - wh) // 2, ww, wh)
        # 工具栏位置
        self._toolbar_adjust()

    def enterEvent(self, event):
        """鼠标进入时显示浮动工具栏"""
        if not self._welcome_mode and not self._pixmap.isNull() and not self._is_fullscreen:
            self._toolbar.show()
        super().enterEvent(event)

    def leaveEvent(self, event):
        """鼠标离开时隐藏浮动工具栏"""
        self._toolbar.hide()
        super().leaveEvent(event)

    def mouseDoubleClickEvent(self, event):
        """双击切换全屏"""
        if self._pixmap.isNull() and self._welcome_mode:
            return
        if event.button() == Qt.MouseButton.LeftButton:
            self._toggle_fullscreen()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor(Color.BG_DARK))

        if self._welcome_mode:
            # 欢迎模式：UI 已通过 widget 显示，这里只画背景
            return

        if not self._pixmap.isNull():
            if self._compare_mode and not self._original_pixmap.isNull():
                self._paint_compare_view(painter)
            else:
                self._paint_normal_view(painter)
        else:
            # 有帧但 pixmap 为空（不应该出现，保险起见）
            painter.setPen(QColor(Color.TEXT_MUTED))
            painter.drawText(
                self.rect(),
                Qt.AlignmentFlag.AlignCenter,
                "预览区域"
            )

    def _paint_normal_view(self, painter: QPainter):
        """常规视图绘制"""
        x, y, scaled_w, scaled_h, _ = self._compute_display_rect()
        scaled_pix = self._pixmap.scaled(
            scaled_w, scaled_h,
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation
        )
        painter.drawPixmap(x, y, scaled_pix)

        # 绘制检测线
        if self._show_line and scaled_h > 0:
            line_y = y + int(self._line_ratio * scaled_h)
            pen = QPen(QColor(0, 255, 0), 2, Qt.PenStyle.DashLine)
            painter.setPen(pen)
            painter.drawLine(x, line_y, x + scaled_w, line_y)

    def _paint_compare_view(self, painter: QPainter):
        """Before/After 对比视图：左右并排显示"""
        w = self.width()
        h = self.height()
        half_w = w // 2

        # 原始帧（左侧）
        orig_w, orig_h = self._original_pixmap.width(), self._original_pixmap.height()
        if orig_w > 0 and orig_h > 0:
            scale = min(half_w / orig_w, h / orig_h)
            sw = int(orig_w * scale)
            sh = int(orig_h * scale)
            ox = (half_w - sw) // 2
            oy = (h - sh) // 2
            scaled_orig = self._original_pixmap.scaled(
                sw, sh,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation
            )
            painter.drawPixmap(ox, oy, scaled_orig)

        # 处理帧（右侧）
        pw, ph = self._pixmap.width(), self._pixmap.height()
        if pw > 0 and ph > 0:
            scale = min((w - half_w) / pw, h / ph)
            sw = int(pw * scale)
            sh = int(ph * scale)
            px = half_w + (w - half_w - sw) // 2
            py = (h - sh) // 2
            scaled_proc = self._pixmap.scaled(
                sw, sh,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation
            )
            painter.drawPixmap(px, py, scaled_proc)

        # 中间分隔线
        pen = QPen(QColor(255, 255, 255), 2, Qt.PenStyle.SolidLine)
        painter.setPen(pen)
        painter.drawLine(half_w, 0, half_w, h)

        # 标签：Before / After
        font = QFont("微软雅黑", 12, QFont.Weight.Bold)
        painter.setFont(font)
        painter.setPen(QColor(255, 255, 255))

        # Before 标签
        before_label = "Before"
        fm = QFontMetrics(font)
        bw = fm.horizontalAdvance(before_label)
        painter.setBrush(QColor(0, 0, 0, 160))
        painter.drawRoundedRect(8, 8, bw + 16, 28, 6, 6)
        painter.drawText(16, 27, before_label)

        # After 标签
        after_label = "After"
        aw = fm.horizontalAdvance(after_label)
        painter.setBrush(QColor(7, 193, 96, 180))
        painter.drawRoundedRect(w - aw - 24, 8, aw + 16, 28, 6, 6)
        painter.drawText(w - aw - 16, 27, after_label)

    def mousePressEvent(self, event):
        """点击画面设置检测线位置"""
        if self._pixmap.isNull() or self._orig_size[1] == 0:
            return

        x, y, scaled_w, scaled_h, _ = self._compute_display_rect()
        mx, my = event.pos().x(), event.pos().y()

        # 判断点击是否在图像显示区域内
        if not (x <= mx <= x + scaled_w and y <= my <= y + scaled_h):
            return

        ratio = (my - y) / scaled_h
        ratio = max(0.0, min(1.0, ratio))
        self._line_ratio = ratio
        self.update()
        self.line_changed.emit(ratio)

