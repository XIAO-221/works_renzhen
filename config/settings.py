# -*- coding: utf-8 -*-
"""
配置管理模块
提供 JSON 配置的持久化读写，支持默认值回退
"""

import json
import os


class ConfigManager:
    DEFAULT_CONFIG = {
        "last_file_path": "",
        "last_stream_url": "rtsp://admin:admin@192.168.1.100:554/live",
        "last_mode": "去雾",
        "line_y_ratio": 0.5,
        "pixels_per_meter": 15.0,
        "tracker": "bytetrack",
        "model_path": "yolo11n.pt",
        "speed_model_path": "yolo11n.pt",
        "custom_model_path": "",
        "custom_models": [],
        "model_dir": "models",
        "output_dir": ".",
        "true_speeds_path": "",
        "window_geometry": None,
        "log_level": "INFO",
        "preview_update_interval": 5,
        "stream_buffer_size": 1,
        "auto_save_config": True
    }

    def __init__(self, path="config.json"):
        self.path = path
        self._data = {}
        self.load()

    def load(self):
        """从 JSON 文件加载配置，文件损坏或缺失时回退到默认值"""
        if os.path.exists(self.path):
            try:
                with open(self.path, "r", encoding="utf-8") as f:
                    loaded = json.load(f)
                # 合并默认值，确保新增字段存在
                self._data = dict(self.DEFAULT_CONFIG)
                self._data.update(loaded)
                return
            except Exception as e:
                print(f"[警告] 配置文件加载失败，使用默认值: {e}")
        self._data = dict(self.DEFAULT_CONFIG)

    def save(self):
        """保存当前配置到 JSON 文件"""
        try:
            with open(self.path, "w", encoding="utf-8") as f:
                json.dump(self._data, f, ensure_ascii=False, indent=2)
        except Exception as e:
            print(f"[警告] 配置文件保存失败: {e}")

    def get(self, key, default=None):
        """获取配置项，若不存在则返回默认值"""
        return self._data.get(key, default)

    def set(self, key, value):
        """设置配置项"""
        self._data[key] = value

    def get_all(self):
        """返回当前配置字典的副本"""
        return dict(self._data)
