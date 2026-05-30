# -*- coding: utf-8 -*-
"""
文件处理工作线程
使用 QRunnable + QThreadPool，支持暂停、取消、进度汇报和预览帧回传
"""

import datetime
import os
import time

import cv2
import numpy as np
from PyQt6.QtCore import QRunnable, pyqtSignal, QObject, QMutex, QWaitCondition


class FileProcessorWorkerSignals(QObject):
    progress = pyqtSignal(int)           # 0-100
    frame_ready = pyqtSignal(np.ndarray) # 中间预览帧
    stats = pyqtSignal(dict)             # 性能统计 {"infer_ms": float}
    finished = pyqtSignal(object)        # 结果：ndarray（图片）或 str（视频路径）
    error = pyqtSignal(str)
    log = pyqtSignal(str)


class FileProcessorWorker(QRunnable):
    """文件处理 worker（图片或视频）"""

    def __init__(self, file_path, mode, model_path=None, config=None,
                 preview_interval=5, output_path=None):
        super().__init__()
        self.file_path = file_path
        self.mode = mode
        self.model_path = model_path
        self.config = config or {}
        self.preview_interval = preview_interval
        self.output_path = output_path
        self.signals = FileProcessorWorkerSignals()
        self._cancelled = False
        self._paused = False
        self._mutex = QMutex()
        self._pause_cond = QWaitCondition()

    def cancel(self):
        self._mutex.lock()
        self._cancelled = True
        self._paused = False
        self._pause_cond.wakeAll()
        self._mutex.unlock()

    def pause(self):
        self._mutex.lock()
        self._paused = True
        self._mutex.unlock()

    def resume(self):
        self._mutex.lock()
        self._paused = False
        self._pause_cond.wakeAll()
        self._mutex.unlock()

    def _check_cancelled(self) -> bool:
        self._mutex.lock()
        try:
            return self._cancelled
        finally:
            self._mutex.unlock()

    def _wait_if_paused(self):
        self._mutex.lock()
        try:
            while self._paused and not self._cancelled:
                self._pause_cond.wait(self._mutex)
        finally:
            self._mutex.unlock()

    def run(self):
        try:
            ext = os.path.splitext(self.file_path)[1].lower()
            if ext in (".jpg", ".png", ".jpeg", ".bmp"):
                self._process_image()
            elif ext in (".mp4", ".avi", ".mov", ".mkv"):
                self._process_video()
            else:
                raise ValueError(f"不支持的文件格式: {ext}")
        except Exception as e:
            self.signals.error.emit(str(e))

    def _create_processor(self):
        from core.processors import get_processor
        if self.mode == "自定义模型":
            if not self.model_path:
                raise ValueError("自定义模型需要提供 model_path")
            return get_processor(self.mode, model_path=self.model_path)
        elif self.mode == "车速检测":
            return get_processor(self.mode, model_path=self.model_path or "yolo11n.pt",
                                 config=self.config)
        else:
            return get_processor(self.mode)

    def _process_image(self):
        img = cv2.imread(self.file_path)
        if img is None:
            raise ValueError("无法读取图片")

        self._wait_if_paused()
        if self._check_cancelled():
            return

        processor = self._create_processor()
        result = processor.process(img)

        if hasattr(processor, "generate_report"):
            try:
                processor.generate_report()
            except Exception as e:
                self.signals.log.emit(f"[警告] 生成报告失败: {e}")

        self.signals.progress.emit(100)
        self.signals.finished.emit(result)

    def _generate_output_path(self):
        """根据输入文件名、输出目录和时间戳生成输出路径"""
        output_dir = self.config.get("output_dir", ".")
        os.makedirs(output_dir, exist_ok=True)
        base = os.path.splitext(os.path.basename(self.file_path))[0]
        timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        return os.path.join(output_dir, f"{base}_enhanced_{timestamp}.mp4")

    def _process_video(self):
        cap = cv2.VideoCapture(self.file_path)
        if not cap.isOpened():
            raise ValueError("无法打开视频文件")

        total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        fps = cap.get(cv2.CAP_PROP_FPS)
        width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))

        out_path = self.output_path or self._generate_output_path()
        ext = os.path.splitext(out_path)[1].lower()

        # 优先 mp4v，失败回退 XVID + .avi
        fourcc = cv2.VideoWriter_fourcc(*"mp4v")
        out = cv2.VideoWriter(out_path, fourcc, fps, (width, height))
        if not out.isOpened() and ext in (".mp4", ".mov"):
            out_path = out_path.replace(ext, ".avi")
            fourcc = cv2.VideoWriter_fourcc(*"XVID")
            out = cv2.VideoWriter(out_path, fourcc, fps, (width, height))
            self.signals.log.emit(f"[警告] mp4v 编码器不可用，已回退到 XVID (.avi)")

        if not out.isOpened():
            cap.release()
            raise RuntimeError("无法初始化视频编码器，请检查系统编解码器")

        processor = self._create_processor()
        count = 0

        try:
            while True:
                if self._check_cancelled():
                    self.signals.log.emit("[信息] 处理已取消")
                    break

                self._wait_if_paused()
                if self._check_cancelled():
                    break

                ret, frame = cap.read()
                if not ret:
                    break

                t0 = time.time()
                result = processor.process(frame)
                infer_ms = (time.time() - t0) * 1000
                self.signals.stats.emit({"infer_ms": infer_ms})
                out.write(result)
                count += 1

                if total > 0:
                    progress = int(count / total * 100)
                    self.signals.progress.emit(progress)

                if count % self.preview_interval == 0:
                    self.signals.frame_ready.emit(result)
        finally:
            cap.release()
            out.release()

            if not self._check_cancelled():
                if hasattr(processor, "generate_report"):
                    try:
                        processor.generate_report()
                    except Exception as e:
                        self.signals.log.emit(f"[警告] 生成报告失败: {e}")
                self.signals.finished.emit(out_path)
            else:
                # 取消时删除未完成的输出文件
                if os.path.exists(out_path):
                    os.remove(out_path)
                self.signals.finished.emit(None)
