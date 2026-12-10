# MonitorCam

把一台普通 Windows 电脑变成**本地监控摄像头**。单文件绿色软件，无需安装，不依赖云服务，所有录像、检测与分析都在本机完成。

Turn an ordinary Windows PC into a **local surveillance camera**. A single portable `.exe` — no installation, no cloud dependency. All recording, detection and analysis run locally.

---

## ✨ 功能特性 / Features

- **多摄像头录制**：自动枚举电脑连接的摄像头，可勾选一路或多路同时录制。
  **Multi-camera recording** — auto-detect connected cameras and record one or several at the same time.
- **自动分段**：录像按设定时长（1–120 分钟）切成小文件，便于查找与删除。
  **Automatic segmentation** — split recordings into clips (1–120 min) for easy browsing and cleanup.
- **存储空间上限**：设定磁盘上限，超出后自动删除最老的分段。
  **Storage quota** — set a disk limit; the oldest clips are auto-deleted when exceeded.
- **内置回放**：自带播放器，进度条上以颜色醒目标记事件，点击即可跳转。
  **Built-in playback** — player with color-coded event markers on the timeline; click to jump.
- **移动侦测 + 人体/物体检测**：本地 YOLOv8 模型，离线运行。
  **Motion detection + person/object detection** — local YOLOv8 model, fully offline.
- **事件筛选**：按类型（异动 / 检测 / 风险）和标签筛选，进度条标记随之隐藏或显示。
  **Event filtering** — filter by type (Motion / Detection / Risk) and label; timeline markers follow the filter.
- **可疑行为分析**：基于 YOLO 的本地规则，识别“伸手触物 / 贴近注视 / 长时间停留”，命中时给录像分段加醒目 ⚠ 标记。
  **Suspicious-behavior analysis** — local YOLO rules flag “reaching / close-staring / lingering”, marking affected clips with ⚠.
- **分时段内容总结**：本地汇总各时段/各摄像头的活动与可疑行为，无需联网。
  **Periodic summary** — local per-camera activity and suspicious-event summary, no internet required.
- **托盘运行**：关闭主窗口最小化到托盘；右键可快速开始/停止录制、预览、打开后台、退出。
  **Tray mode** — closing the window hides it to the tray; right-click for quick start/stop, preview, web console and quit.
- **开机自启动**：可设置开机后静默启动到托盘（不弹出主窗口）。
  **Autostart** — optionally start on boot straight to the tray (no main window).
- **局域网 Web 后台**：手机/平板浏览器远程控制开始/停止录制、选择摄像头、查看实时画面与回放（含事件标记、筛选、点击跳转），支持访问密码。
  **LAN web console** — control recording, pick cameras, watch live view and playback (with event markers, filters and click-to-jump) from a phone/tablet browser; optional access password.
- **预览（只看不录）**：进入预览但不下盘录像。
  **Preview (view without recording)** — watch cameras without writing video.
- **批量管理**：回放列表支持多选 / 全选 / 批量删除。
  **Batch management** — multi-select / select-all / batch delete in the playback list.
- **中英文双语**：桌面端跟随系统语言并可在设置中切换；网页后台可在页面上切换语言。
  **Bilingual (中文 / English)** — desktop follows the system language with a manual override; the web console has its own language toggle.

---

## 📦 下载 / Download

> 绿色免安装，解压/复制后直接双击 `MonitorCam.exe` 即可运行。目标电脑无需安装 Python 或任何依赖。
> Portable — just double-click `MonitorCam.exe`. The target PC does not need Python or any dependencies.

- 最新版请到右侧 [Releases](https://github.com/yourname/MonitorCam/releases) 下载 `MonitorCam.exe`（约 113 MB，已内置 YOLO 模型与图标）。
- Download the latest `MonitorCam.exe` (~113 MB, YOLO model and icon embedded) from [Releases](https://github.com/yourname/MonitorCam/releases).

> 提示：首次启动或刚解压时 Windows SmartScreen 可能提示，点击“更多信息 → 仍要运行”即可（本项目未做付费代码签名证书）。
> Note: Windows SmartScreen may warn on first run — choose “More info → Run anyway” (the project is not signed with a paid code-signing certificate).

---

## 🚀 从源码运行 / Run from source

要求 / Requirements：Windows 10/11，Python 3.13（建议使用 venv）。

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python run.py
```

YOLO 模型文件已随仓库提供：`MonitorCam/assets/yolov8n.onnx`（约 12 MB），无需额外下载。
The YOLO model is already included at `MonitorCam/assets/yolov8n.onnx` (~12 MB) — no extra download.

## 🔨 打包 / Build

```powershell
python -m PyInstaller --noconfirm --clean --onefile --windowed --name MonitorCam `
  --icon app.ico `
  --add-data "MonitorCam\assets;MonitorCam\assets" `
  --exclude-module PySide6.QtWebEngineCore --exclude-module PySide6.QtWebEngineWidgets `
  --exclude-module PySide6.QtPdf --exclude-module PySide6.QtPdfWidgets `
  --exclude-module PySide6.QtQml --exclude-module PySide6.QtQuick --exclude-module PySide6.QtQuickWidgets `
  run.py
```

生成文件位于 `dist\MonitorCam.exe`。
The output is `dist\MonitorCam.exe`.

---

## 🌐 局域网后台 / Web console

1. 在桌面端「设置」中开启“局域网后台”，可自定义端口与访问密码（留空则无需密码）。
   Enable the web console in desktop Settings; set a custom port and an optional access password.
2. 同一局域网内，用手机/平板浏览器访问 `http://<电脑IP>:<端口>`。
   From a phone/tablet on the same LAN, open `http://<PC-IP>:<port>`.

后台支持：开始/停止录制、选择摄像头、实时画面、回放（事件标记 + 筛选 + 点击跳转）、批量删除、内容总结。
The console supports start/stop, camera selection, live view, playback (event markers + filters + click-to-jump), batch delete and summary.

---

## ⚙️ 配置与数据 / Configuration & data

- 配置：`%APPDATA%\MonitorCam\config.json`
  Config: `%APPDATA%\MonitorCam\config.json`
- 事件与分段索引：`%APPDATA%\MonitorCam\monitor.db`
  Event/segment index: `%APPDATA%\MonitorCam\monitor.db`
- 默认录像目录：`%USERPROFILE%\Videos\MonitorCam\`（每摄像头一个子目录）
  Default storage: `%USERPROFILE%\Videos\MonitorCam\` (one subfolder per camera)

---

## 📁 项目结构 / Project layout

```
MonitorCam/
  app.py          # 主窗口、托盘、设置、录制/预览控制
  camera.py       # 摄像头枚举、录制/预览线程、自动分段、存储清理
  detector.py     # YOLOv8 检测器 + 移动侦测
  risk.py         # 可疑行为规则判定
  playback.py     # 回放窗口（播放器、时间轴标记、筛选、批量删除）
  summary.py      # 分时段内容总结
  webserver.py    # 局域网 HTTP 服务
  webui.py        # 网页后台（自包含单页，含中英文切换）
  database.py     # SQLite 存储
  storage.py      # 存储空间统计与自动清理
  config.py       # 配置、开机自启、资源路径
  framehub.py     # 最新帧缓存（供网页实时画面）
  i18n.py         # 中英文文案表与翻译函数
  assets/         # yolov8n.onnx、app.png
run.py            # 开发运行入口
app.ico           # 应用图标
MonitorCam.spec   # PyInstaller 配置
requirements.txt
```

---

## 📜 许可证 / License

本项目采用 [MIT License](LICENSE)。
This project is licensed under the [MIT License](LICENSE).

> 说明：内置的 YOLOv8n ONNX 模型版权归其原项目（Ultralytics）所有，本仓库仅作为运行时资源随附，请遵循其相应许可。
> Note: the bundled YOLOv8n ONNX model belongs to its original project (Ultralytics) and is included only as a runtime asset; please follow its respective license.
