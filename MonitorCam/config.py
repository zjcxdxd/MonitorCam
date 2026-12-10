"""全局配置与路径工具。"""
import json
import os
import sys

APP_NAME = "MonitorCam"


def app_data_dir():
    base = os.environ.get("APPDATA") or os.path.expanduser("~")
    d = os.path.join(base, APP_NAME)
    os.makedirs(d, exist_ok=True)
    return d


def resource_path(rel):
    """返回打包后仍可用的资源路径（如 assets/yolov8n.onnx）。"""
    if getattr(sys, "frozen", False):
        return os.path.join(getattr(sys, "_MEIPASS", ""), "MonitorCam", rel)
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), rel)


def default_storage_dir():
    home = os.path.expanduser("~")
    return os.path.join(home, "Videos", "MonitorCam")


AUTOSTART_RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
AUTOSTART_VALUE_NAME = "MonitorCam"


def apply_autostart(enabled):
    """注册/取消开机自启动（仅打包版有效）。返回是否成功。"""
    if not getattr(sys, "frozen", False):
        return False
    try:
        import winreg
        key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, AUTOSTART_RUN_KEY, 0,
                             winreg.KEY_SET_VALUE)
        if enabled:
            winreg.SetValueEx(key, AUTOSTART_VALUE_NAME, 0, winreg.REG_SZ,
                              f'"{sys.executable}" --tray')
        else:
            try:
                winreg.DeleteValue(key, AUTOSTART_VALUE_NAME)
            except FileNotFoundError:
                pass
        winreg.CloseKey(key)
        return True
    except Exception:
        return False


DEFAULTS = {
    "storage_dir": default_storage_dir(),
    "segment_minutes": 5,
    "storage_limit_mb": 2048,
    "resolution": "native",          # native | 1280x720 | 640x480
    "detection_enabled": True,
    "detect_fps": 2,
    "motion_enabled": True,
    "motion_sensitivity": "medium",  # low | medium | high
    "motion_min_score": 0.0015,      # 触发移动事件的运动像素占比阈值
    "motion_debounce": 5,            # 两次移动事件最小间隔（秒）
    "detect_debounce": 3,            # 两次检测事件最小间隔（秒）
    "yolo_conf": 0.40,
    "yolo_nms": 0.45,
    "risk_enabled": True,           # 可疑行为分析（基于 YOLO 规则，本地）
    "risk_linger_seconds": 15,      # 人员持续出现超过该秒数判为“长时间停留”
    "selected_cameras": [],
    "preview_enabled": True,
    "summary_span": "hour",          # hour | day
    "language": "auto",             # auto | zh | en
    "autostart": False,              # 开机自启动（启动到托盘）
    "web_enabled": False,            # 局域网后台开关
    "web_port": 8000,                # 局域网后台端口
    "web_password": "",              # 局域网后台访问密码（留空表示无需密码）
}


class Config:
    def __init__(self):
        self.path = os.path.join(app_data_dir(), "config.json")
        self.data = dict(DEFAULTS)
        self.load()

    def load(self):
        try:
            with open(self.path, "r", encoding="utf-8") as f:
                d = json.load(f)
            if isinstance(d, dict):
                for k in DEFAULTS:
                    if k in d:
                        self.data[k] = d[k]
        except Exception:
            pass

    def save(self):
        try:
            os.makedirs(os.path.dirname(self.path), exist_ok=True)
            with open(self.path, "w", encoding="utf-8") as f:
                json.dump(self.data, f, ensure_ascii=False, indent=2)
        except Exception:
            pass

    def get(self, key, default=None):
        if default is not None:
            return self.data.get(key, default)
        return self.data.get(key, DEFAULTS.get(key))

    def set(self, key, value):
        self.data[key] = value
        self.save()

    def update(self, d):
        self.data.update(d)
        self.save()
