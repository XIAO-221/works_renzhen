# 智能交通图像增强系统

基于 PyQt6 的桌面应用，提供交通监控图像/视频的增强处理和目标检测功能。

## 功能

| 模式 | 说明 |
|------|------|
| 去雾 | 暗通道先验算法，移除画面雾气、还原对比度 |
| 去雨 | 形态学滤波 + 修复，去除雨线 |
| 去雾 + 去雨 | 先去雨再去雾，适合恶劣天气视频 |
| 自定义模型 | 加载自有 YOLO 权重做目标检测 |
| 车速检测 | YOLO 跟踪 + 标定线，估算车辆速度并计数 |

## 截图

![主界面](screenshots/screenshot_20260530_112254.png)

## 安装

### 环境要求

- Python 3.9+
- Windows / Linux / macOS

### 步骤

```bash
# 克隆仓库
git clone https://github.com/XIAO-221/works_renzhen.git
cd works_renzhen

# 安装依赖
pip install -r requirements.txt

# 下载模型文件（车速检测/自定义模型需要）
# 将 yolo11n.pt 放入项目根目录
```

### 运行

```bash
python main.py
```

## 使用说明

### 批量文件处理

1. 选择处理模式（去雾/去雨/自定义模型/车速检测）
2. 在「批量文件」Tab 中添加图片或视频文件
3. 点击「开始处理」
4. 处理完成后可保存或导出结果

### 实时视频流

1. 切换到「实时视频」Tab
2. 点击「打开摄像头」或输入 RTSP 流地址
3. 实时预览处理效果

### 车速检测

1. 选择「车速检测」模式
2. 配置模型权重和跟踪算法（ByteTrack / BoT-SORT / DeepSORT）
3. 拖动检测线调整位置
4. 设置像素比例（px/m）用于速度换算
5. 处理完成后可导出 Excel/JSON 报告

## 项目结构

```
├── main.py              # 程序入口
├── config.json          # 用户配置文件
├── requirements.txt     # Python 依赖
├── CLAUDE.md            # 项目文档
│
├── config/              # 配置管理
├── core/                # 图像处理算法
│   ├── DehazeProcessor     # 去雾
│   ├── DerainProcessor     # 去雨
│   └── SpeedEstimationProcessor  # 车速检测
├── gui/                 # PyQt6 界面组件
├── workers/             # 工作线程
└── utils/               # 工具函数
```

## 依赖

- opencv-python — 图像处理
- ultralytics — YOLO 目标检测
- deep-sort-realtime — 多目标跟踪
- PyQt6 — 桌面 GUI
- matplotlib — 数据可视化
- openpyxl — Excel 导出

## 作者

- **XIAO-221** — [GitHub](https://github.com/XIAO-221)
- 邮箱: 2576278728@qq.com

## 许可证

Copyright © 2026 李亚飞
