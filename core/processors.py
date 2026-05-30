# -*- coding: utf-8 -*-
"""
图像处理算法核心模块
包含去雾、去雨等传统算法，以及 YOLO 自定义模型、车速检测处理器。
"""

import csv
import os
import time
from collections import defaultdict

import cv2
import matplotlib
import matplotlib.pyplot as plt
import numpy as np

matplotlib.use("Agg")

# 尝试导入 Ultralytics YOLO 库
try:
    from ultralytics import YOLO
except ImportError:
    YOLO = None

os.environ["KMP_DUPLICATE_LIB_OK"] = "TRUE"


class DehazeProcessor:
    """暗通道先验去雾处理器"""

    @staticmethod
    def dark_channel(im, size=15):
        b, g, r = cv2.split(im)
        dc = cv2.min(cv2.min(r, g), b)
        kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (size, size))
        dark = cv2.erode(dc, kernel)
        return dark

    @staticmethod
    def atmospheric_light(im, dark):
        h, w = im.shape[:2]
        imsz = h * w
        numpx = int(max(imsz / 1000, 1))
        darkvec = dark.reshape(imsz)
        imvec = im.reshape(imsz, 3)
        indices = darkvec.argsort()[imsz - numpx:]
        atmsum = np.zeros([1, 3])
        for ind in indices:
            atmsum += imvec[ind]
        A = atmsum / numpx
        return A

    @staticmethod
    def transmission_estimate(im, A, size=15):
        omega = 0.95
        im3 = np.empty(im.shape, im.dtype)
        for ind in range(3):
            im3[:, :, ind] = im[:, :, ind] / A[0, ind]
        transmission = 1 - omega * DehazeProcessor.dark_channel(im3, size)
        return transmission

    @staticmethod
    def recover(im, t, A, tx=0.1):
        res = np.empty(im.shape, im.dtype)
        t = cv2.max(t, tx)
        for ind in range(3):
            res[:, :, ind] = (im[:, :, ind] - A[0, ind]) / t + A[0, ind]
        return np.clip(res, 0, 1)

    @staticmethod
    def process(img):
        src = img.astype("float64") / 255
        dark = DehazeProcessor.dark_channel(src)
        A = DehazeProcessor.atmospheric_light(src, dark)
        te = DehazeProcessor.transmission_estimate(src, A)
        te = cv2.bilateralFilter(te.astype(np.float32), 9, 75, 75)
        recovered = DehazeProcessor.recover(src, te, A)
        recovered = np.uint8(recovered * 255)
        detail = cv2.detailEnhance(recovered, sigma_s=10, sigma_r=0.15)
        return detail


class DerainProcessor:
    """形态学去雨处理器"""

    @staticmethod
    def process(img):
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (3, 3))
        blackhat = cv2.morphologyEx(gray, cv2.MORPH_BLACKHAT, kernel)
        _, rain_mask = cv2.threshold(blackhat, 25, 255, cv2.THRESH_BINARY)
        result = cv2.inpaint(img, rain_mask, 3, cv2.INPAINT_TELEA)
        gaussian = cv2.GaussianBlur(result, (0, 0), 3)
        sharpened = cv2.addWeighted(result, 1.5, gaussian, -0.5, 0)
        return sharpened


class CustomModelProcessor:
    """YOLO 自定义模型处理器"""

    def __init__(self, model_path):
        self.model_path = model_path
        self.model = None
        if YOLO is None:
            raise ImportError(
                "未检测到 ultralytics 库，无法加载 YOLO 模型。\n"
                "请执行安装命令：pip install ultralytics"
            )
        try:
            self.model = YOLO(model_path)
            print(f"[信息] 模型加载成功: {model_path}")
        except Exception as e:
            raise RuntimeError(f"模型加载失败: {e}")

    def process(self, frame):
        if self.model is None:
            print("[警告] 模型未加载，返回原图")
            return frame
        try:
            results = self.model.predict(frame, verbose=False)
            annotated = results[0].plot()
            return annotated
        except Exception as e:
            print(f"[错误] 推理失败: {e}")
            return frame


class SpeedEstimationLogger:
    def __init__(self, true_speeds=None):
        self.reset_logs()
        self.log_file = "speed_estimation_log.csv"
        with open(self.log_file, "w", newline="") as f:
            writer = csv.writer(f)
            writer.writerow([
                "count", "track_id", "vehicle_type", "detection_confidence",
                "pred_speed", "true_speed", "error", "direction", "frame_num"
            ])
        # 真实速度标定数据，仅用于评估模式；默认 None 表示不计算误差
        self.true_speeds = true_speeds
        self.count = 0

    def reset_logs(self):
        self.confidences = []
        self.errors = []
        self.speed_changes = []
        self.track_history = defaultdict(list)
        self.vehicle_counts = {
            "car": 0,
            "motorcycle": 0,
            "bus": 0,
            "truck": 0
        }

    def log_estimation(self, track_id, vehicle_type, conf, pred_speed, direction, frame_num):
        self.count += 1
        if self.true_speeds is not None:
            true_speed = self.true_speeds.get(self.count, -1)
            error = abs(pred_speed - true_speed) if true_speed != -1 else -1
        else:
            true_speed = -1
            error = -1

        if vehicle_type in self.vehicle_counts:
            self.vehicle_counts[vehicle_type] += 1

        with open(self.log_file, "a", newline="") as f:
            writer = csv.writer(f)
            writer.writerow([
                self.count, track_id, vehicle_type, conf,
                pred_speed, true_speed, error, direction, frame_num
            ])

        if self.true_speeds is not None and true_speed != -1:
            self.confidences.append(conf)
            self.errors.append(error)

        self.track_history[track_id].append((frame_num, pred_speed))

    def calculate_metrics(self):
        metrics = {}
        if self.true_speeds is not None and len(self.errors) > 0:
            errors = np.array(self.errors)
            metrics.update({
                "MAE": np.mean(errors),
                "MSE": np.mean(errors ** 2),
                "Error>10km/h": np.sum(errors > 10) / len(errors),
                "Avg Confidence": np.mean(self.confidences),
                "Low Confidence": np.sum(np.array(self.confidences) < 0.5) / len(self.confidences)
            })

        changes = []
        for track_id, history in self.track_history.items():
            if len(history) > 1:
                speeds = [h[1] for h in history]
                changes.extend(np.abs(np.diff(speeds)))
        if changes:
            metrics["Speed Change>20km/h"] = np.sum(np.array(changes) > 20) / len(changes)

        metrics.update(self.vehicle_counts)
        return metrics

    def generate_report(self, output_dir="report"):
        os.makedirs(output_dir, exist_ok=True)
        metrics = self.calculate_metrics()

        with open(f"{output_dir}/summary.txt", "w") as f:
            f.write("=== Vehicle Speed Estimation Report ===\n")
            f.write(f"Evaluation Time: {time.strftime('%Y-%m-%d %H:%M:%S')}\n")

            f.write("\n[Vehicle Counts]\n")
            for vehicle_type, count in self.vehicle_counts.items():
                f.write(f"{vehicle_type:<15}: {count}\n")

            if self.true_speeds is not None:
                f.write("\n[Key Metrics]\n")
                for k, v in metrics.items():
                    if k not in self.vehicle_counts:
                        f.write(f"{k:<20}: {v:.4f}\n")
            else:
                f.write("\n[Note] 未提供真实速度标定数据，仅统计车辆数量\n")

        plt.figure(figsize=(15, 10))
        plt.subplot(2, 2, 1)
        plt.hist(self.confidences, bins=20, range=(0, 1))
        plt.title("Detection Confidence Distribution")

        plt.subplot(2, 2, 2)
        if self.true_speeds is not None and self.errors:
            plt.hist(self.errors, bins=20)
            plt.title("Speed Error Distribution")
        else:
            plt.text(0.5, 0.5, "No ground truth data",
                     ha="center", va="center", transform=plt.gca().transAxes)
            plt.title("Speed Error Distribution (N/A)")

        plt.subplot(2, 2, 3)
        if self.true_speeds is not None and len(self.confidences) >= 2:
            x = np.array(self.confidences)
            y = np.array(self.errors)
            plt.scatter(x, y, alpha=0.5)
            coeffs = np.polyfit(x, y, deg=1)
            trend_line = np.poly1d(coeffs)
            plt.plot(
                x, trend_line(x), "r--",
                label=f"Trend: y={coeffs[0]:.2f}x+{coeffs[1]:.2f}"
            )
            correlation = np.corrcoef(x, y)[0, 1]
            plt.text(
                0.05, 0.95,
                f"Corr: {correlation:.2f}\nSlope: {coeffs[0]:.2f}",
                transform=plt.gca().transAxes,
                bbox=dict(facecolor="white", alpha=0.8)
            )
            plt.title("Confidence vs Error")
            plt.xlabel("Confidence")
            plt.ylabel("Error (km/h)")
            plt.legend()
        else:
            plt.text(0.5, 0.5, "No ground truth data",
                     ha="center", va="center", transform=plt.gca().transAxes)
            plt.title("Confidence vs Error (N/A)")

        plt.tight_layout()
        plt.savefig(f"{output_dir}/analysis_plots.png")
        plt.close()

    def export_excel(self, output_path: str):
        """导出检测结果为 Excel"""
        try:
            import openpyxl
        except ImportError:
            raise ImportError("导出 Excel 需要安装 openpyxl: pip install openpyxl")
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "车速检测结果"
        headers = [
            "count", "track_id", "vehicle_type", "detection_confidence",
            "pred_speed", "true_speed", "error", "direction", "frame_num"
        ]
        ws.append(headers)
        if os.path.exists(self.log_file):
            with open(self.log_file, "r", newline="", encoding="utf-8") as f:
                reader = csv.reader(f)
                next(reader, None)
                for row in reader:
                    ws.append(row)
        wb.save(output_path)

    def export_json(self, output_path: str):
        """导出检测结果为 JSON"""
        import json
        data = []
        if os.path.exists(self.log_file):
            with open(self.log_file, "r", newline="", encoding="utf-8") as f:
                reader = csv.DictReader(f)
                for row in reader:
                    data.append(row)
        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)


class SpeedEstimationProcessor:
    """
    车辆速度估计与计数处理器
    基于 YOLO 跟踪，检测穿越标定线的车辆并估算速度
    """

    def __init__(self, model_path="yolo11n.pt", config=None):
        if YOLO is None:
            raise ImportError(
                "未检测到 ultralytics 库，无法加载 YOLO 模型。\n"
                "请执行安装命令：pip install ultralytics"
            )
        self.model = YOLO(model_path)
        self.config = config or {}
        self.logger = SpeedEstimationLogger(
            true_speeds=self.config.get("true_speeds")
        )
        self.track_history = defaultdict(list)
        self.crossed_objects = set()
        self.line_y = self.config.get("line_y")
        self.line_y_ratio = self.config.get("line_y_ratio")
        self.pixels_per_meter = self.config.get("pixels_per_meter", 15)
        self.frame_count = 0
        self.on_vehicle_crossed = None  # callback(track_id, type, speed, direction, frame_num)

        # 跟踪算法配置
        self.tracker = self.config.get("tracker", "bytetrack")
        self._tracker_file = f"{self.tracker}.yaml"

        # DeepSORT 初始化（如需要）
        self._deepsort = None
        if self.tracker == "deepsort":
            try:
                from deep_sort_realtime.deepsort_tracker import DeepSort
                self._deepsort = DeepSort(max_age=30)
            except ImportError:
                raise ImportError(
                    "使用 DeepSORT 需安装 deep-sort-realtime：\n"
                    "pip install deep-sort-realtime"
                )

        # 跟踪质量统计
        self._prev_track_ids = set()
        self._prev_boxes = {}  # track_id -> (x, y)
        self.id_switch_count = 0
        self.lost_count = 0
        self.active_count = 0
        self.total_unique_ids = set()
        self.on_tracking_stats = None  # callback(active, lost, idsw, total_ids)
        self.last_detections = []  # 最新帧的检测结果，供 UI 悬停显示

    def _update_tracking_stats(self, current_track_ids, current_boxes):
        """更新跟踪质量统计并触发回调"""
        lost_this_frame = len(self._prev_track_ids - current_track_ids)
        self.lost_count += lost_this_frame
        self.active_count = len(current_track_ids)
        self.total_unique_ids.update(current_track_ids)

        # 启发式 ID Switch 检测：位置相近但 ID 变化
        for tid, (cx, cy) in current_boxes.items():
            if tid in self._prev_track_ids:
                continue
            for prev_tid, (px, py) in self._prev_boxes.items():
                if prev_tid not in current_track_ids:
                    dist = ((cx - px) ** 2 + (cy - py) ** 2) ** 0.5
                    if dist < 50:  # 50 像素阈值
                        self.id_switch_count += 1
                        break

        self._prev_track_ids = current_track_ids
        self._prev_boxes = current_boxes

        if self.on_tracking_stats is not None:
            self.on_tracking_stats(
                self.active_count, self.lost_count,
                self.id_switch_count, len(self.total_unique_ids)
            )

    def _track_ultralytics(self, frame):
        """使用 ultralytics 原生跟踪（ByteTrack / BoT-SORT）"""
        results = self.model.track(
            frame, persist=True, classes=[2, 3, 5, 7],
            tracker=self._tracker_file, verbose=False
        )
        return results[0]

    def _track_deepsort(self, frame):
        """使用 DeepSort 进行跟踪"""
        results = self.model.predict(frame, classes=[2, 3, 5, 7], verbose=False)
        det = results[0]

        detections = []
        if det.boxes is not None:
            for box, conf, cls in zip(det.boxes.xyxy, det.boxes.conf, det.boxes.cls):
                x1, y1, x2, y2 = box.tolist()
                detections.append(([x1, y1, x2 - x1, y2 - y1], conf.item(), int(cls.item())))

        tracks = self._deepsort.update_tracks(detections, frame=frame)

        # 将 DeepSort 结果转换为与 ultralytics 兼容的格式
        class FakeBoxes:
            def __init__(self):
                self.id = None
                self.xywh = None
                self.cls = None
                self.conf = None

        fake_result = type('Result', (), {'boxes': FakeBoxes()})()

        track_ids = []
        xywh_list = []
        cls_list = []
        conf_list = []

        for track in tracks:
            if not track.is_confirmed():
                continue
            track_id = track.track_id
            # DeepSort 的 track_id 是字符串，转为 int 以便后续 torch.tensor 处理
            try:
                track_id = int(track_id)
            except (TypeError, ValueError):
                # 无法转 int 时使用哈希值（保持一致性）
                track_id = abs(hash(str(track_id))) % (10 ** 8)
            x1, y1, x2, y2 = track.to_ltrb()
            cx, cy = (x1 + x2) / 2, (y1 + y2) / 2
            w, h = x2 - x1, y2 - y1
            cls = track.det_class if hasattr(track, 'det_class') else 2
            conf = track.score if hasattr(track, 'score') and track.score is not None else 0.8

            track_ids.append(track_id)
            xywh_list.append([cx, cy, w, h])
            cls_list.append(int(cls))
            conf_list.append(float(conf))

        if track_ids:
            import torch
            fake_result.boxes.id = torch.tensor(track_ids)
            fake_result.boxes.xywh = torch.tensor(xywh_list)
            fake_result.boxes.cls = torch.tensor(cls_list)
            fake_result.boxes.conf = torch.tensor(conf_list)
        else:
            fake_result.boxes.id = None

        return fake_result

    def process(self, frame):
        """
        对单帧图像执行车辆跟踪与速度估计，并在画面上绘制检测框与计数信息

        参数:
            frame: numpy.ndarray，OpenCV BGR 格式

        返回:
            numpy.ndarray，绘制了检测结果的图像，BGR 格式
        """
        self.frame_count += 1
        h, w = frame.shape[:2]
        if self.line_y_ratio is not None:
            self.line_y = int(self.line_y_ratio * h)
        elif self.line_y is None:
            self.line_y = h // 2

        if self.tracker == "deepsort":
            det_result = self._track_deepsort(frame)
        else:
            det_result = self._track_ultralytics(frame)
        cv2.line(frame, (0, self.line_y), (w, self.line_y), (0, 255, 0), 2)

        current_track_ids = set()
        current_boxes = {}
        frame_detections = []

        if det_result.boxes.id is not None:
            boxes = det_result.boxes.xywh.cpu()
            track_ids = det_result.boxes.id.int().cpu().tolist()
            classes_list = det_result.boxes.cls.int().cpu().tolist()
            confidences = det_result.boxes.conf.cpu().tolist()

            for box, track_id, cls, conf in zip(boxes, track_ids, classes_list, confidences):
                x, y, width, height = box
                center_x, center_y = int(x), int(y)
                half_w, half_h = int(width / 2), int(height / 2)
                bbox = (int(x) - half_w, int(y) - half_h, int(x) + half_w, int(y) + half_h)
                vehicle_type = {
                    2: "car", 3: "motorcycle", 5: "bus", 7: "truck"
                }.get(cls, f"class_{cls}")

                current_track_ids.add(track_id)
                current_boxes[track_id] = (center_x, center_y)

                track = self.track_history[track_id]
                track.append((center_x, center_y, time.time(), cls))
                if len(track) > 30:
                    track.pop(0)

                if len(track) >= 2:
                    prev_y = track[-2][1]
                    current_y = track[-1][1]

                    crossed_same = (prev_y < self.line_y and current_y >= self.line_y
                                    and track_id not in self.crossed_objects)
                    crossed_opp = (prev_y > self.line_y and current_y <= self.line_y
                                   and track_id not in self.crossed_objects)

                    if crossed_same or crossed_opp:
                        direction = "opposite" if prev_y < self.line_y else "same"
                        self.crossed_objects.add(track_id)

                        # 使用短窗口计算瞬时速度，避免全轨迹平均的系统性偏差
                        window_size = min(10, len(track))
                        x1, y1, t1, _ = track[-window_size]
                        x2, y2, t2, _ = track[-1]

                        distance_pixels = ((x2 - x1) ** 2 + (y2 - y1) ** 2) ** 0.5
                        distance_meters = distance_pixels / self.pixels_per_meter
                        time_diff = t2 - t1

                        if time_diff > 0:
                            speed_kmh = (distance_meters / time_diff) * 3.6

                            self.logger.log_estimation(
                                track_id=track_id,
                                vehicle_type=vehicle_type,
                                conf=conf,
                                pred_speed=speed_kmh,
                                direction=direction,
                                frame_num=self.frame_count
                            )

                            if self.on_vehicle_crossed is not None:
                                self.on_vehicle_crossed(
                                    track_id, vehicle_type, speed_kmh,
                                    direction, self.frame_count
                                )

                # 计算当前帧的瞬时速度（基于短窗口）
                current_speed = None
                if len(track) >= 3:
                    wx1, wy1, wt1, _ = track[-3]
                    wx2, wy2, wt2, _ = track[-1]
                    wd = ((wx2 - wx1) ** 2 + (wy2 - wy1) ** 2) ** 0.5
                    wdt = wt2 - wt1
                    if wdt > 0:
                        current_speed = (wd / self.pixels_per_meter / wdt) * 3.6

                frame_detections.append({
                    "bbox": bbox,
                    "track_id": track_id,
                    "label": vehicle_type,
                    "conf": float(conf),
                    "speed": current_speed,
                })

                cv2.rectangle(
                    frame,
                    (int(x - width / 2), int(y - height / 2)),
                    (int(x + width / 2), int(y + height / 2)),
                    (255, 0, 0), 2
                )
                cv2.putText(
                    frame, f"ID: {track_id}",
                    (int(x - width / 2), int(y - height / 2) - 10),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 0, 0), 2
                )

        self._update_tracking_stats(current_track_ids, current_boxes)

        counts_text = (
            f"Total: {self.logger.count} | Car: {self.logger.vehicle_counts['car']} | "
            f"Motorcycle: {self.logger.vehicle_counts['motorcycle']} | "
            f"Bus: {self.logger.vehicle_counts['bus']} | Truck: {self.logger.vehicle_counts['truck']}"
        )
        cv2.putText(
            frame, counts_text,
            (20, 40), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 0, 255), 2
        )

        # 在画面上叠加跟踪算法与质量指标
        stats_text = (
            f"Tracker: {self.tracker.upper()} | Active: {self.active_count} | "
            f"Lost: {self.lost_count} | IDSW: {self.id_switch_count}"
        )
        cv2.putText(
            frame, stats_text,
            (20, h - 20), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 0), 2
        )

        self.last_detections = frame_detections

        return frame

    def generate_report(self, output_dir="report"):
        """生成速度估计评估报告（CSV 日志 + 汇总文本 + 可视化图表）"""
        self.logger.generate_report(output_dir)

    def export_excel(self, output_path: str):
        """导出检测结果为 Excel"""
        self.logger.export_excel(output_path)

    def export_json(self, output_path: str):
        """导出检测结果为 JSON"""
        self.logger.export_json(output_path)


def get_processor(mode, model_path=None, config=None):
    """
    处理器工厂函数

    参数:
        mode: 模式名称字符串
        model_path: 自定义模型或车速检测的模型路径
        config: 可选配置字典（目前仅车速检测使用）

    返回:
        具有 process(img) 方法的处理器实例
    """
    if mode == "去雾":
        return DehazeProcessor()
    elif mode == "去雨":
        return DerainProcessor()
    elif mode == "去雾 + 去雨":
        class ComboProcessor:
            @staticmethod
            def process(img):
                tmp = DerainProcessor.process(img)
                return DehazeProcessor.process(tmp)
        return ComboProcessor()
    elif mode == "自定义模型":
        if model_path is None:
            raise ValueError("使用自定义模型时，必须提供 model_path 参数")
        return CustomModelProcessor(model_path)
    elif mode == "车速检测":
        if model_path is None:
            raise ValueError("车速检测需要提供 model_path 参数")
        return SpeedEstimationProcessor(model_path, config=config)
    else:
        raise ValueError(f"未知的处理模式: {mode}")
