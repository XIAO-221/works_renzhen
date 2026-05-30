# -*- coding: utf-8 -*-
"""
实时性能监控面板
FPS 曲线、CPU/GPU 占用率、推理耗时柱状图
"""

import time
from collections import deque

import psutil
from PyQt6.QtCore import QTimer
from PyQt6.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QLabel

from gui.theme import Color

try:
    import pyqtgraph as pg
    pg.setConfigOptions(antialias=True)
except ImportError:
    pg = None

try:
    import GPUtil
except ImportError:
    GPUtil = None


class PerformancePanel(QWidget):
    """
    可折叠的性能监控面板
    内部使用 pyqtgraph 绘制实时曲线和柱状图
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self._fps_history = deque(maxlen=60)      # 最近 60 秒 FPS
        self._infer_history = deque(maxlen=60)    # 最近 60 帧推理耗时(ms)
        self._cpu_history = deque(maxlen=60)      # 最近 60 秒 CPU 占用
        self._gpu_history = deque(maxlen=60)      # 最近 60 秒 GPU 占用

        self._start_time = time.time()
        self._has_gpu = GPUtil is not None

        self._setup_ui()
        self._setup_timers()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(6)
        layout.setContentsMargins(8, 8, 8, 8)

        if pg is None:
            layout.addWidget(
                QLabel("pyqtgraph 未安装，性能监控不可用\npip install pyqtgraph")
            )
            return

        # 标题行 + 实时数值
        title_layout = QHBoxLayout()
        title_layout.addWidget(QLabel("实时性能监控"))
        self.fps_label = QLabel("FPS: --")
        self.infer_label = QLabel("推理: -- ms")
        self.cpu_label = QLabel("CPU: --")
        self.gpu_label = QLabel("GPU: --" if self._has_gpu else "GPU: N/A")
        if not self._has_gpu:
            self.gpu_label.setToolTip("安装 gputil 后可显示 GPU 占用：pip install gputil")
        title_layout.addStretch()
        title_layout.addWidget(self.fps_label)
        title_layout.addWidget(self.infer_label)
        title_layout.addWidget(self.cpu_label)
        title_layout.addWidget(self.gpu_label)
        layout.addLayout(title_layout)

        # 图表区域
        self.plot_widget = pg.GraphicsLayoutWidget()
        layout.addWidget(self.plot_widget, 1)

        # 第一行：FPS 曲线 + 推理耗时柱状图
        self.fps_plot = self.plot_widget.addPlot(title="FPS (最近60秒)")
        self.fps_plot.setMenuEnabled(False)
        self.fps_plot.setMouseEnabled(x=False, y=False)
        self.fps_plot.setYRange(0, 60)
        self.fps_plot.showGrid(x=True, y=True, alpha=0.3)
        self.fps_curve = self.fps_plot.plot(
            pen=pg.mkPen(color="#07C160", width=2)
        )

        self.plot_widget.nextColumn()
        self.infer_plot = self.plot_widget.addPlot(
            title="推理耗时 ms (最近60帧)"
        )
        self.infer_plot.setMenuEnabled(False)
        self.infer_plot.setMouseEnabled(x=False, y=False)
        self.infer_plot.showGrid(x=True, y=True, alpha=0.3)
        self.infer_bar = pg.BarGraphItem(
            x=list(range(60)), height=[0] * 60, width=0.8,
            brush=pg.mkBrush("#2196F3")
        )
        self.infer_plot.addItem(self.infer_bar)

        # 第二行：CPU/GPU 占用
        self.plot_widget.nextRow()
        self.cpu_plot = self.plot_widget.addPlot(title="CPU 占用 %")
        self.cpu_plot.setMenuEnabled(False)
        self.cpu_plot.setMouseEnabled(x=False, y=False)
        self.cpu_plot.setYRange(0, 100)
        self.cpu_plot.showGrid(x=True, y=True, alpha=0.3)
        self.cpu_curve = self.cpu_plot.plot(
            pen=pg.mkPen(color="#FF9800", width=2)
        )

        self.plot_widget.nextColumn()
        if self._has_gpu:
            self.gpu_plot = self.plot_widget.addPlot(title="GPU 占用 %")
            self.gpu_plot.setMenuEnabled(False)
            self.gpu_plot.setMouseEnabled(x=False, y=False)
            self.gpu_plot.setYRange(0, 100)
            self.gpu_plot.showGrid(x=True, y=True, alpha=0.3)
            self.gpu_curve = self.gpu_plot.plot(
                pen=pg.mkPen(color="#9C27B0", width=2)
            )
        else:
            self.gpu_plot = None

    def _setup_timers(self):
        # 每秒更新一次系统监控（CPU/GPU）
        if pg is None:
            return
        self.sys_timer = QTimer(self)
        self.sys_timer.timeout.connect(self._update_sys_stats)
        self.sys_timer.start(1000)

    def _update_sys_stats(self):
        """每秒采样系统资源"""
        # 防御：若 UI 未初始化则不执行
        if not hasattr(self, "cpu_label"):
            return

        cpu = psutil.cpu_percent(interval=None)
        self._cpu_history.append(cpu)
        self.cpu_label.setText(f"CPU: {cpu:.0f}%")
        # CPU 阈值：<60% 绿，60-80% 黄，>80% 红
        if cpu < 60:
            self.cpu_label.setObjectName("metricGood")
        elif cpu < 80:
            self.cpu_label.setObjectName("metricWarn")
        else:
            self.cpu_label.setObjectName("metricBad")
        self.cpu_label.style().unpolish(self.cpu_label)
        self.cpu_label.style().polish(self.cpu_label)

        if self._has_gpu:
            try:
                gpus = GPUtil.getGPUs()
                if gpus:
                    gpu = gpus[0].load * 100
                    self._gpu_history.append(gpu)
                    self.gpu_label.setText(f"GPU: {gpu:.0f}%")
                    # GPU 阈值：<70% 绿，70-90% 黄，>90% 红
                    if gpu < 70:
                        self.gpu_label.setObjectName("metricGood")
                    elif gpu < 90:
                        self.gpu_label.setObjectName("metricWarn")
                    else:
                        self.gpu_label.setObjectName("metricBad")
                    self.gpu_label.style().unpolish(self.gpu_label)
                    self.gpu_label.style().polish(self.gpu_label)
                else:
                    self._gpu_history.append(0)
            except Exception:
                self._gpu_history.append(0)
        else:
            self._gpu_history.append(0)

        self._redraw_plots()

    def update_fps(self, fps: float):
        """由外部调用：更新当前 FPS"""
        self._fps_history.append(fps)
        self.fps_label.setText(f"FPS: {fps:.1f}")
        # 阈值染色：>=20 绿，10-20 黄，<10 红
        if fps >= 20:
            self.fps_label.setObjectName("metricGood")
        elif fps >= 10:
            self.fps_label.setObjectName("metricWarn")
        else:
            self.fps_label.setObjectName("metricBad")
        self.fps_label.style().unpolish(self.fps_label)
        self.fps_label.style().polish(self.fps_label)

    def update_inference(self, infer_ms: float):
        """由外部调用：更新最近一帧推理耗时"""
        self._infer_history.append(infer_ms)
        self.infer_label.setText(f"推理: {infer_ms:.1f} ms")
        # 阈值染色：<30ms 绿，30-50ms 黄，>50ms 红
        if infer_ms < 30:
            self.infer_label.setObjectName("metricGood")
        elif infer_ms < 50:
            self.infer_label.setObjectName("metricWarn")
        else:
            self.infer_label.setObjectName("metricBad")
        self.infer_label.style().unpolish(self.infer_label)
        self.infer_label.style().polish(self.infer_label)

    def _redraw_plots(self):
        """重绘所有图表"""
        if pg is None:
            return

        # FPS 曲线
        if self._fps_history:
            x = list(range(len(self._fps_history)))
            self.fps_curve.setData(x, list(self._fps_history))
            self.fps_plot.setXRange(0, 60)

        # 推理耗时柱状图
        if self._infer_history:
            h = list(self._infer_history)
            x = list(range(len(h)))
            self.infer_bar.setOpts(x=x, height=h)
            self.infer_plot.setXRange(-1, 60)
            max_h = max(h) if max(h) > 0 else 100
            self.infer_plot.setYRange(0, max_h * 1.2)

        # CPU
        if self._cpu_history:
            x = list(range(len(self._cpu_history)))
            self.cpu_curve.setData(x, list(self._cpu_history))
            self.cpu_plot.setXRange(0, 60)

        # 去掉 _gpu_plot 前面的下划线，_gpu_history 按需检查
        if self.gpu_plot and self._gpu_history:
            x = list(range(len(self._gpu_history)))
            self.gpu_curve.setData(x, list(self._gpu_history))
            self.gpu_plot.setXRange(0, 60)
