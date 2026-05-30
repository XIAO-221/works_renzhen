# -*- coding: utf-8 -*-
"""
实时视频流工作线程
使用 QThread + 丢弃式帧队列，确保处理端始终消费最新帧，消除延迟累积
"""

import time
from collections import deque
from threading import Thread

import cv2
import numpy as np
from PyQt6.QtCore import QThread, pyqtSignal, QMutex


class StreamWorker(QThread):
    """
    实时视频流处理线程
    内部使用独立读取线程 + maxlen=1 队列，处理循环总是取最新帧
    """

    frame_ready = pyqtSignal(np.ndarray, float)   # processed_frame, fps
    stats = pyqtSignal(dict)                      # 性能统计 {"infer_ms": float}
    error = pyqtSignal(str)
    stopped_signal = pyqtSignal()
    log = pyqtSignal(str)

    def __init__(self, source, processor, parent=None):
        super().__init__(parent)
        self.source = source          # int (camera) or str (URL)
        self.processor = processor
        self._running = False
        self._paused = False
        self._mutex = QMutex()
        self._frame_queue = deque(maxlen=1)

    def _is_running(self):
        self._mutex.lock()
        try:
            return self._running
        finally:
            self._mutex.unlock()

    def _is_paused(self):
        self._mutex.lock()
        try:
            return self._paused
        finally:
            self._mutex.unlock()

    def is_paused(self):
        """公共接口：查询暂停状态"""
        return self._is_paused()

    def run(self):
        cap = cv2.VideoCapture(self.source)
        if not cap.isOpened():
            self.error.emit(f"无法打开视频源: {self.source}")
            self.stopped_signal.emit()
            return

        self._running = True
        self._paused = False

        # 启动独立读取线程，持续抓取最新帧到队列
        def _read_loop():
            while self._is_running():
                ret, frame = cap.read()
                if ret:
                    self._frame_queue.append(frame)
                else:
                    time.sleep(0.01)

        reader = Thread(target=_read_loop, daemon=True)
        reader.start()

        fps_counter = 0
        fps = 0.0
        last_time = time.time()

        try:
            while self._is_running():
                if self._is_paused():
                    time.sleep(0.05)
                    continue

                if not self._frame_queue:
                    time.sleep(0.001)
                    continue

                # 取最新帧（旧的已被丢弃）
                frame = self._frame_queue.pop()

                t0 = time.time()
                processed = self.processor.process(frame)
                infer_ms = (time.time() - t0) * 1000
                self.stats.emit({"infer_ms": infer_ms})

                # 计算 FPS
                fps_counter += 1
                current_time = time.time()
                elapsed = current_time - last_time
                if elapsed >= 1.0:
                    fps = fps_counter / elapsed
                    fps_counter = 0
                    last_time = current_time

                self.frame_ready.emit(processed, fps)
        finally:
            cap.release()
            self._frame_queue.clear()
            self.stopped_signal.emit()

    def stop(self):
        self._mutex.lock()
        self._running = False
        self._mutex.unlock()
        self.wait(3000)

    def pause(self):
        self._mutex.lock()
        self._paused = True
        self._mutex.unlock()

    def resume(self):
        self._mutex.lock()
        self._paused = False
        self._mutex.unlock()
