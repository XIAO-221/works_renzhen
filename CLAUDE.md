# 项目概述

**智能交通图像增强系统** — 基于 PyQt6 的桌面应用，提供交通监控图像/视频的去雾、去雨、YOLO 目标检测和车速估计功能。

## 技术栈

- **语言**: Python 3.11
- **GUI**: PyQt6
- **图像处理**: OpenCV, NumPy, Pillow, Matplotlib
- **深度学习**: Ultralytics YOLO, DeepSORT
- **其他**: psutil, pyqtgraph, openpyxl

## 项目结构

```
├── main.py                       # 程序入口
├── version.py                    # 版本信息 (v2.0.0)
├── config.json                   # 用户配置文件
├── requirements.txt              # Python 依赖列表
│
├── config/
│   ├── __init__.py
│   └── settings.py               # ConfigManager — JSON 配置读写
│
├── core/
│   ├── __init__.py
│   └── processors.py             # 核心算法模块
│       ├── DehazeProcessor       # 暗通道先验去雾
│       ├── DerainProcessor       # 形态学去雨
│       ├── CustomModelProcessor  # YOLO 自定义模型
│       └── SpeedEstimationProcessor  # 车速检测 + 计数 + 报告
│
├── gui/
│   ├── __init__.py
│   ├── main_window.py            # 主窗口 (QMainWindow)
│   ├── control_panel.py          # 左侧控制面板
│   ├── video_widget.py           # 视频预览组件
│   ├── log_panel.py              # 日志面板
│   ├── styles.py                 # QSS 微信风格样式
│   ├── theme.py                  # 颜色/字体主题
│   ├── model_manager_page.py     # 模型库管理页面
│   ├── settings_dialog.py        # 设置对话框
│   ├── performance_panel.py      # 性能监控面板
│   ├── report_page.py            # 报告页面
│   ├── dataset_page.py           # 数据集页面
│   └── error_dialog.py           # 错误提示对话框
│
├── workers/
│   ├── __init__.py
│   ├── stream_worker.py          # 实时视频流处理线程
│   └── file_processor_worker.py  # 文件批量处理线程
│
├── utils/
│   ├── __init__.py
│   └── image_utils.py            # 图像格式转换工具
│
├── screenshots/                  # 截图输出目录
├── report/                       # 车速检测报告输出
└── .claude/                      # Claude Code 配置
```

## 核心功能

| 模式 | 说明 |
|------|------|
| 去雾 | 暗通道先验算法，移除画面雾气 |
| 去雨 | 形态学滤波 + 修复，去除雨线 |
| 去雾 + 去雨 | 先去雨再去雾组合处理 |
| 自定义模型 | 加载自有 YOLO 权重做目标检测 |
| 车速检测 | YOLO 跟踪 + 标定线，估算速度并计数 |

## 运行方式

```bash
pip install -r requirements.txt
python main.py
```

## 开发规范

- 编码: UTF-8
- GUI: PyQt6, 微信风格 QSS
- 图像格式: OpenCV BGR (内部统一使用)
- 线程模型: QThread (流) / QRunnable (文件)
