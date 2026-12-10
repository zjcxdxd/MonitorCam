"""轻量国际化：统一的中英文文案表与 tr() 翻译函数。

桌面端语言由 config["language"] 控制（auto/zh/en），启动时解析后设置全局语言；
网页后台在 webui.py 中独立实现客户端语言切换。
"""
_current = "zh"

_STRINGS = {
    # ---- 主窗口 ----
    "app_title": {"zh": "MonitorCam 监控摄像头", "en": "MonitorCam Surveillance Camera"},
    "start_rec": {"zh": "开始录制", "en": "Start Recording"},
    "stop_rec": {"zh": "停止录制", "en": "Stop Recording"},
    "preview": {"zh": "预览", "en": "Preview"},
    "stop_preview": {"zh": "停止预览", "en": "Stop Preview"},
    "playback": {"zh": "视频回放", "en": "Playback"},
    "summary": {"zh": "内容总结", "en": "Summary"},
    "settings": {"zh": "设置", "en": "Settings"},
    "refresh_cams": {"zh": "刷新摄像头列表", "en": "Refresh Cameras"},
    "available_cams": {"zh": "可用摄像头（勾选需要录制的）：", "en": "Available cameras (check to record):"},
    "live_preview": {"zh": "实时预览：", "en": "Live preview:"},
    "status": {"zh": "状态：", "en": "Status: "},
    "storage": {"zh": "存储：", "en": "Storage: "},
    "web_label_off": {"zh": "局域网后台：未启用", "en": "Web console: disabled"},

    # ---- 状态 ----
    "status_idle": {"zh": "状态：未录制", "en": "Status: not recording"},
    "status_starting": {"zh": "状态：正在启动…", "en": "Status: starting…"},
    "status_recording": {"zh": "状态：录制中…", "en": "Status: recording…"},
    "status_stopped": {"zh": "状态：已停止录制", "en": "Status: recording stopped"},
    "status_previewing": {"zh": "状态：预览中（未录制）", "en": "Status: previewing (not recording)"},
    "status_preview_stopped": {"zh": "状态：已停止预览", "en": "Status: preview stopped"},
    "no_cameras": {"zh": "状态：未检测到可用摄像头，请检查连接后点击刷新。",
                   "en": "Status: no camera detected. Check the connection and click Refresh."},
    "cam_starting": {"zh": "摄像头 {id} 启动中…", "en": "Camera {id} starting…"},
    "preview_closed": {"zh": "实时预览已关闭（可在设置中开启）",
                       "en": "Live preview disabled (enable it in Settings)"},
    "storage_info": {"zh": "存储路径：{dir}\n已用：{used} MB / 上限：{limit} MB",
                     "en": "Storage path: {dir}\nUsed: {used} MB / Limit: {limit} MB"},
    "web_label_on": {"zh": "局域网后台：{url}\n同一局域网内用手机/平板浏览器访问",
                     "en": "Web console: {url}\nOpen it on a phone/tablet in the same LAN"},
    "recent_event": {"zh": "最近事件：{t}　摄像头 {id}　{label}",
                     "en": "Latest event: {t}  Camera {id}  {label}"},
    "cam_event": {"zh": "摄像头 {id}：{msg}", "en": "Camera {id}: {msg}"},

    # ---- 托盘 ----
    "tray_tooltip": {"zh": "MonitorCam 监控摄像头", "en": "MonitorCam Surveillance Camera"},
    "tray_show": {"zh": "显示主窗口", "en": "Show Main Window"},
    "tray_open_web": {"zh": "打开局域网后台", "en": "Open Web Console"},
    "tray_quit": {"zh": "退出程序", "en": "Quit"},
    "tray_started": {"zh": "已启动到托盘，右键图标可操作。", "en": "Started in the tray. Right-click the icon to operate."},
    "tray_minimized_title": {"zh": "MonitorCam", "en": "MonitorCam"},
    "tray_minimized_body": {"zh": "程序已最小化到托盘，右键托盘图标可退出或停止录制。",
                            "en": "Minimized to the tray. Right-click the tray icon to quit or stop recording."},
    "web_toast_title": {"zh": "MonitorCam 局域网后台已开启", "en": "MonitorCam web console enabled"},
    "web_toast_body": {"zh": "在手机浏览器访问：{url}", "en": "Open on your phone: {url}"},

    # ---- 设置 ----
    "settings_title": {"zh": "设置", "en": "Settings"},
    "storage_path": {"zh": "视频存储路径：", "en": "Video storage path:"},
    "browse": {"zh": "浏览…", "en": "Browse…"},
    "segment_len": {"zh": "分段时长：", "en": "Segment length:"},
    "storage_limit": {"zh": "存储空间上限：", "en": "Storage limit:"},
    "resolution": {"zh": "录制分辨率：", "en": "Recording resolution:"},
    "res_native": {"zh": "原始分辨率", "en": "Native resolution"},
    "res_720": {"zh": "1280×720", "en": "1280×720"},
    "res_640": {"zh": "640×480", "en": "640×480"},
    "detect_enable": {"zh": "启用 YOLO 物体/人体检测", "en": "Enable YOLO object/person detection"},
    "detect_fps": {"zh": "检测频率：", "en": "Detection rate:"},
    "motion_enable": {"zh": "启用移动侦测", "en": "Enable motion detection"},
    "motion_sens": {"zh": "移动侦测灵敏度：", "en": "Motion sensitivity:"},
    "sens_low": {"zh": "低（较少误报）", "en": "Low (fewer false alarms)"},
    "sens_medium": {"zh": "中", "en": "Medium"},
    "sens_high": {"zh": "高（更灵敏）", "en": "High (more sensitive)"},
    "detect_conf": {"zh": "检测置信度阈值：", "en": "Detection confidence:"},
    "risk_enable": {"zh": "启用可疑行为分析（本地 YOLO 规则：伸手触物/贴近/长时间停留）",
                    "en": "Enable suspicious behavior analysis (local YOLO rules: reaching/close/lingering)"},
    "risk_linger": {"zh": "“长时间停留”判定时长：", "en": "\"Lingering\" threshold:"},
    "preview_enable": {"zh": "录制时显示实时预览", "en": "Show live preview while recording"},
    "autostart": {"zh": "开机自启动（启动后最小化到托盘）", "en": "Start on boot (minimize to tray)"},
    "web_enable": {"zh": "启用局域网后台（手机浏览器远程控制）", "en": "Enable LAN web console (remote control)"},
    "web_port": {"zh": "后台端口：", "en": "Web port:"},
    "web_password": {"zh": "后台访问密码：", "en": "Web password:"},
    "web_password_placeholder": {"zh": "留空表示无需密码", "en": "Leave empty for no password"},
    "summary_span": {"zh": "内容总结粒度：", "en": "Summary granularity:"},
    "span_hour": {"zh": "按小时", "en": "Hourly"},
    "span_day": {"zh": "按天", "en": "Daily"},
    "language_label": {"zh": "语言：", "en": "Language:"},
    "lang_auto": {"zh": "跟随系统", "en": "Follow system"},
    "lang_zh": {"zh": "中文", "en": "中文"},
    "lang_en": {"zh": "English", "en": "English"},
    "lang_restart_hint": {"zh": "语言修改后将在下次启动时生效。", "en": "Language changes take effect after restarting."},
    "unit_minutes": {"zh": " 分钟", "en": " min"},
    "unit_seconds": {"zh": " 秒", "en": " s"},
    "unit_fps": {"zh": " 帧/秒", "en": " fps"},

    # ---- 提示/消息 ----
    "msg_fill_path": {"zh": "请填写存储路径", "en": "Please enter a storage path"},
    "msg_model_fail": {"zh": "模型加载失败", "en": "Model load failed"},
    "msg_model_fail_body": {"zh": "无法加载检测模型：{e}\n检测功能将被关闭。",
                            "en": "Failed to load the detection model: {e}\nDetection will be disabled."},
    "msg_tip": {"zh": "提示", "en": "Notice"},
    "msg_autostart_only_exe": {"zh": "开机自启仅对打包版（exe）生效。", "en": "Autostart only works in the packaged (exe) version."},
    "msg_select_cam": {"zh": "请先勾选至少一个摄像头。", "en": "Please check at least one camera."},
    "msg_recording_now": {"zh": "正在录制中。", "en": "Already recording."},
    "msg_stop_first": {"zh": "正在录制中，请先停止录制。", "en": "Recording in progress. Please stop first."},
    "msg_previewing": {"zh": "正在预览中。", "en": "Already previewing."},
    "msg_mkdir_fail": {"zh": "无法创建存储目录：{e}", "en": "Failed to create the storage directory: {e}"},
    "cam_open_fail": {"zh": "无法打开摄像头", "en": "Cannot open camera"},
    "cam_lost": {"zh": "摄像头连接丢失", "en": "Camera connection lost"},
    "msg_web_fail": {"zh": "局域网后台启动失败", "en": "Web console failed to start"},
    "msg_web_fail_body": {"zh": "端口 {port} 无法监听：{err}\n请更换端口后重试。",
                          "en": "Cannot listen on port {port}: {err}\nPlease choose another port."},
    "msg_choose_storage_dir": {"zh": "选择视频存储路径", "en": "Choose video storage path"},
    "unknown_error": {"zh": "未知错误", "en": "Unknown error"},
    "cam_name": {"zh": "摄像头 {i}", "en": "Camera {i}"},
    "preview_overlay": {"zh": "预览（未录制）", "en": "Preview (not recording)"},

    # ---- 回放 ----
    "playback_title": {"zh": "视频回放", "en": "Playback"},
    "segments": {"zh": "录像分段：", "en": "Recordings:"},
    "select_all": {"zh": "全选", "en": "Select All"},
    "select_none": {"zh": "全不选", "en": "Select None"},
    "delete_selected": {"zh": "删除选中", "en": "Delete Selected"},
    "select_segment": {"zh": "请选择左侧录像分段", "en": "Select a recording on the left"},
    "play": {"zh": "播放", "en": "Play"},
    "pause": {"zh": "暂停", "en": "Pause"},
    "stop": {"zh": "停止", "en": "Stop"},
    "prev_frame": {"zh": "上一帧", "en": "Prev Frame"},
    "next_frame": {"zh": "下一帧", "en": "Next Frame"},
    "speed_label": {"zh": "速度：", "en": "Speed:"},
    "open_folder": {"zh": "打开所在文件夹", "en": "Open Containing Folder"},
    "delete_segment": {"zh": "删除该分段", "en": "Delete This Segment"},
    "filter_type": {"zh": "类型筛选：", "en": "Type:"},
    "filter_label": {"zh": "标签筛选：", "en": "Labels:"},
    "col_time": {"zh": "时间", "en": "Time"},
    "col_type": {"zh": "类型", "en": "Type"},
    "col_label": {"zh": "标签", "en": "Label"},
    "col_conf": {"zh": "置信度", "en": "Confidence"},
    "cannot_open": {"zh": "无法打开该录像文件", "en": "Cannot open this video file"},
    "delete_title": {"zh": "删除录像", "en": "Delete Recording"},
    "delete_confirm_one": {"zh": "确定删除该分段吗？\n{name}", "en": "Delete this segment?\n{name}"},
    "delete_confirm_many": {"zh": "确定删除选中的 {n} 个分段吗？", "en": "Delete {n} selected segments?"},
    "delete_fail": {"zh": "删除失败", "en": "Delete failed"},
    "partial_delete_fail": {"zh": "部分删除失败", "en": "Some files failed to delete"},
    "deleted_selected": {"zh": "已删除所选分段", "en": "Deleted selected segments"},
    "deleted_one": {"zh": "已删除该分段", "en": "Deleted this segment"},
    "open_fail": {"zh": "打开失败", "en": "Open failed"},
    "folder_gone": {"zh": "该文件所在目录已不存在。", "en": "The containing folder no longer exists."},
    "select_hint": {"zh": "请先在左侧选择要删除的分段（可按住 Ctrl 或 Shift 多选，或点“全选”）。",
                    "en": "Select segments on the left first (Ctrl/Shift for multi-select, or \"Select All\")."},

    # ---- 事件类型/标签 ----
    "kind_motion": {"zh": "异动", "en": "Motion"},
    "kind_detection": {"zh": "检测", "en": "Detection"},
    "kind_risk": {"zh": "风险", "en": "Risk"},
    "label_motion": {"zh": "异动", "en": "Motion"},
    "label_person": {"zh": "检测到人", "en": "Person detected"},
    "label_detected": {"zh": "检测到{name}", "en": "Detected: {name}"},
    "risk_reach": {"zh": "疑似伸手触物", "en": "Reaching for objects"},
    "risk_close": {"zh": "疑似贴近注视", "en": "Close / staring"},
    "risk_linger": {"zh": "长时间停留", "en": "Lingering"},
    "storage_event": {"zh": "自动清理 {n} 个旧分段", "en": "Auto-cleaned {n} old segments"},

    # ---- 总结 ----
    "summary_generated": {"zh": "生成时间：{t}", "en": "Generated at: {t}"},
    "summary_range": {"zh": "统计范围：{span}，按{unit}汇总", "en": "Range: {span}, grouped by {unit}"},
    "summary_unit_hour": {"zh": "小时", "en": "hour"},
    "summary_unit_day": {"zh": "天", "en": "day"},
    "summary_recent24": {"zh": "最近24小时", "en": "last 24 hours"},
    "summary_recent7": {"zh": "最近7天", "en": "last 7 days"},
    "summary_none": {"zh": "该时间段内未检测到任何异常活动。", "en": "No unusual activity detected in this period."},
    "summary_each_title": {"zh": "各时段活动：", "en": "Activity by period:"},
    "summary_risk_part": {"zh": "⚠ 可疑行为 {n} 次", "en": "⚠ suspicious {n}×"},
    "summary_motion_part": {"zh": "异动 {n} 次", "en": "motion {n}×"},
    "summary_person_part": {"zh": "检测到人 {n} 次", "en": "person {n}×"},
    "summary_detect_part": {"zh": "检测到物体 {n} 次", "en": "object {n}×"},
    "summary_obj_part": {"zh": "物体：{obj}", "en": "objects: {obj}"},
    "summary_total_title": {"zh": "总体统计：", "en": "Overall:"},
    "summary_none2": {"zh": "- 无检测事件", "en": "- no events"},
    "summary_cam_line": {"zh": "- {cam}：可疑行为 {risk} 次，异动 {motion} 次，检测到人 {person} 次，检测事件 {detect} 次",
                         "en": "- {cam}: suspicious {risk}×, motion {motion}×, person {person}×, detection {detect}×"},
}


def set_language(lang):
    global _current
    _current = lang if lang in ("zh", "en") else "zh"


def get_language():
    return _current


def resolve_language(configured):
    """把 config 的 language(auto/zh/en) 解析为 zh/en。"""
    if configured in ("zh", "en"):
        return configured
    try:
        from PySide6.QtCore import QLocale
        name = QLocale.system().name()
        return "zh" if name.lower().startswith("zh") else "en"
    except Exception:
        return "zh"


def tr(key, **kwargs):
    d = _STRINGS.get(key)
    if not d:
        return key
    s = d.get(_current, d.get("zh", key))
    if kwargs:
        try:
            s = s.format(**kwargs)
        except Exception:
            pass
    return s
