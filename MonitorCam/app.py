"""主窗口与程序入口。"""
import os
import sys
import threading
import webbrowser

import cv2
from PySide6.QtCore import Qt, QObject, Signal, QTimer
from PySide6.QtGui import QImage, QPixmap, QCloseEvent, QIcon
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QGridLayout,
    QLabel, QPushButton, QListWidget, QListWidgetItem, QScrollArea, QDialog,
    QDialogButtonBox, QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox,
    QCheckBox, QFileDialog, QMessageBox, QFormLayout, QSplitter, QFrame,
    QSystemTrayIcon, QMenu,
)

from . import config, storage, framehub, webserver
from .camera import Recorder, Previewer, enumerate_cameras
from .database import DB
from .detector import Detector
from .playback import PlaybackDialog
from .summary import summarize
from .i18n import tr, set_language, resolve_language


def _bgr_to_qimage(frame):
    rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    h, w, _ = rgb.shape
    return QImage(rgb.data, w, h, 3 * w, QImage.Format_RGB888).copy()


class Bridge(QObject):
    preview = Signal(int, object)
    event = Signal(int, object)
    segment = Signal(int, object)
    error = Signal(int, str)
    preview_error = Signal(int, str)


class WebBridge(QObject):
    start_requested = Signal(list)
    stop_requested = Signal()
    select_requested = Signal(list)
    refresh_requested = Signal()
    preview_requested = Signal(list)
    preview_stop_requested = Signal()


class SettingsDialog(QDialog):
    def __init__(self, cfg, parent=None):
        super().__init__(parent)
        self.cfg = cfg
        self.setWindowTitle(tr("settings_title"))
        self.setMinimumWidth(460)
        form = QFormLayout(self)

        row = QHBoxLayout()
        self.storage_edit = QLineEdit(cfg.get("storage_dir"))
        browse = QPushButton(tr("browse"))
        browse.clicked.connect(self._browse)
        row.addWidget(self.storage_edit, 1)
        row.addWidget(browse)
        form.addRow(tr("storage_path"), row)

        self.segment_spin = QSpinBox()
        self.segment_spin.setRange(1, 120)
        self.segment_spin.setSuffix(tr("unit_minutes"))
        self.segment_spin.setValue(int(cfg.get("segment_minutes")))
        form.addRow(tr("segment_len"), self.segment_spin)

        self.limit_spin = QSpinBox()
        self.limit_spin.setRange(100, 1048576)
        self.limit_spin.setSuffix(" MB")
        self.limit_spin.setValue(int(cfg.get("storage_limit_mb")))
        form.addRow(tr("storage_limit"), self.limit_spin)

        self.resolution_box = QComboBox()
        for key, label in [("native", tr("res_native")), ("1280x720", tr("res_720")),
                           ("640x480", tr("res_640"))]:
            self.resolution_box.addItem(label, key)
        idx = self.resolution_box.findData(cfg.get("resolution"))
        self.resolution_box.setCurrentIndex(max(0, idx))
        form.addRow(tr("resolution"), self.resolution_box)

        self.detect_check = QCheckBox(tr("detect_enable"))
        self.detect_check.setChecked(bool(cfg.get("detection_enabled")))
        form.addRow("", self.detect_check)

        self.detect_fps_spin = QSpinBox()
        self.detect_fps_spin.setRange(1, 10)
        self.detect_fps_spin.setSuffix(tr("unit_fps"))
        self.detect_fps_spin.setValue(int(cfg.get("detect_fps")))
        form.addRow(tr("detect_fps"), self.detect_fps_spin)

        self.motion_check = QCheckBox(tr("motion_enable"))
        self.motion_check.setChecked(bool(cfg.get("motion_enabled")))
        form.addRow("", self.motion_check)

        self.sens_box = QComboBox()
        for key, label in [("low", tr("sens_low")), ("medium", tr("sens_medium")),
                           ("high", tr("sens_high"))]:
            self.sens_box.addItem(label, key)
        idx = self.sens_box.findData(cfg.get("motion_sensitivity"))
        self.sens_box.setCurrentIndex(max(0, idx))
        form.addRow(tr("motion_sens"), self.sens_box)

        self.conf_spin = QDoubleSpinBox()
        self.conf_spin.setRange(0.10, 0.90)
        self.conf_spin.setSingleStep(0.05)
        self.conf_spin.setValue(float(cfg.get("yolo_conf")))
        form.addRow(tr("detect_conf"), self.conf_spin)

        self.risk_check = QCheckBox(tr("risk_enable"))
        self.risk_check.setChecked(bool(cfg.get("risk_enabled")))
        form.addRow("", self.risk_check)

        self.risk_linger_spin = QSpinBox()
        self.risk_linger_spin.setRange(5, 600)
        self.risk_linger_spin.setSuffix(tr("unit_seconds"))
        self.risk_linger_spin.setValue(int(cfg.get("risk_linger_seconds")))
        form.addRow(tr("risk_linger"), self.risk_linger_spin)

        self.preview_check = QCheckBox(tr("preview_enable"))
        self.preview_check.setChecked(bool(cfg.get("preview_enabled")))
        form.addRow("", self.preview_check)

        self.autostart_check = QCheckBox(tr("autostart"))
        self.autostart_check.setChecked(bool(cfg.get("autostart")))
        form.addRow("", self.autostart_check)

        self.web_check = QCheckBox(tr("web_enable"))
        self.web_check.setChecked(bool(cfg.get("web_enabled")))
        form.addRow("", self.web_check)

        self.web_port_spin = QSpinBox()
        self.web_port_spin.setRange(1, 65535)
        self.web_port_spin.setValue(int(cfg.get("web_port")))
        form.addRow(tr("web_port"), self.web_port_spin)

        self.web_password_edit = QLineEdit(cfg.get("web_password"))
        self.web_password_edit.setEchoMode(QLineEdit.Password)
        self.web_password_edit.setPlaceholderText(tr("web_password_placeholder"))
        form.addRow(tr("web_password"), self.web_password_edit)

        self.span_box = QComboBox()
        for key, label in [("hour", tr("span_hour")), ("day", tr("span_day"))]:
            self.span_box.addItem(label, key)
        idx = self.span_box.findData(cfg.get("summary_span"))
        self.span_box.setCurrentIndex(max(0, idx))
        form.addRow(tr("summary_span"), self.span_box)

        self.language_box = QComboBox()
        for key, label in [("auto", tr("lang_auto")), ("zh", tr("lang_zh")),
                           ("en", tr("lang_en"))]:
            self.language_box.addItem(label, key)
        idx = self.language_box.findData(cfg.get("language"))
        self.language_box.setCurrentIndex(max(0, idx))
        form.addRow(tr("language_label"), self.language_box)
        hint = QLabel(tr("lang_restart_hint"))
        hint.setStyleSheet("color:#8a94a6;")
        form.addRow("", hint)

        buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self._save)
        buttons.rejected.connect(self.reject)
        form.addRow(buttons)

    def _browse(self):
        d = QFileDialog.getExistingDirectory(self, tr("msg_choose_storage_dir"), self.storage_edit.text())
        if d:
            self.storage_edit.setText(d)

    def _save(self):
        d = self.storage_edit.text().strip()
        if not d:
            QMessageBox.warning(self, tr("msg_tip"), tr("msg_fill_path"))
            return
        self.cfg.update({
            "storage_dir": d,
            "segment_minutes": self.segment_spin.value(),
            "storage_limit_mb": self.limit_spin.value(),
            "resolution": self.resolution_box.currentData(),
            "detection_enabled": self.detect_check.isChecked(),
            "detect_fps": self.detect_fps_spin.value(),
            "motion_enabled": self.motion_check.isChecked(),
            "motion_sensitivity": self.sens_box.currentData(),
            "yolo_conf": round(self.conf_spin.value(), 2),
            "risk_enabled": self.risk_check.isChecked(),
            "risk_linger_seconds": self.risk_linger_spin.value(),
            "preview_enabled": self.preview_check.isChecked(),
            "summary_span": self.span_box.currentData(),
            "language": self.language_box.currentData(),
            "autostart": self.autostart_check.isChecked(),
            "web_enabled": self.web_check.isChecked(),
            "web_port": self.web_port_spin.value(),
            "web_password": self.web_password_edit.text().strip(),
        })
        autostart = self.autostart_check.isChecked()
        if autostart:
            if not config.apply_autostart(True):
                QMessageBox.information(self, tr("msg_tip"), tr("msg_autostart_only_exe"))
        else:
            config.apply_autostart(False)
        parent = self.parent()
        if parent is not None and hasattr(parent, "apply_web_server"):
            parent.apply_web_server(interactive=True)
        self.accept()


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(tr("app_title"))
        self.resize(1180, 720)

        self.app_icon = QIcon(config.resource_path("assets/app.png"))
        self.setWindowIcon(self.app_icon)
        QApplication.instance().setWindowIcon(self.app_icon)

        self.cfg = config.Config()
        set_language(resolve_language(self.cfg.get("language")))
        self.db = DB()
        self.detector = None
        self.recorders = {}
        self.stop_event = None
        self.previewers = {}
        self.preview_stop_event = None
        self.bridge = Bridge()
        self.cameras = []

        self._state_lock = threading.Lock()
        self._recording_ids = set()
        self._previewing_ids = set()
        self.frame_hub = framehub.FrameHub()
        self.web_bridge = WebBridge()
        self.web = None
        self._web_port_applied = None
        self._web_password_applied = None

        self.bridge.preview.connect(self._on_preview)
        self.bridge.event.connect(self._on_event)
        self.bridge.segment.connect(self._on_segment)
        self.bridge.error.connect(self._on_error)
        self.bridge.preview_error.connect(self._on_preview_error)

        self.web_bridge.start_requested.connect(self._web_start_recording)
        self.web_bridge.stop_requested.connect(self.stop_recording)
        self.web_bridge.select_requested.connect(self._web_select_cameras)
        self.web_bridge.refresh_requested.connect(self._refresh_cameras)
        self.web_bridge.preview_requested.connect(self._web_start_preview)
        self.web_bridge.preview_stop_requested.connect(self.stop_preview)

        self._build_ui()
        self._quitting = False
        self._tray_notice_shown = False
        self._setup_tray()
        self._refresh_cameras()

        self.storage_timer = QTimer(self)
        self.storage_timer.timeout.connect(self._update_storage_info)
        self.storage_timer.start(5000)
        self._update_storage_info()

        self.apply_web_server(interactive=False)

    # ---------- UI ----------
    def _build_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)

        top = QHBoxLayout()
        self.start_btn = QPushButton(tr("start_rec"))
        self.start_btn.setStyleSheet("font-weight:bold;")
        self.start_btn.clicked.connect(lambda: self.start_recording())
        top.addWidget(self.start_btn)

        self.stop_btn = QPushButton(tr("stop_rec"))
        self.stop_btn.setEnabled(False)
        self.stop_btn.clicked.connect(self.stop_recording)
        top.addWidget(self.stop_btn)

        self.preview_btn = QPushButton(tr("preview"))
        self.preview_btn.clicked.connect(self._toggle_preview)
        top.addWidget(self.preview_btn)

        top.addSpacing(16)
        playback_btn = QPushButton(tr("playback"))
        playback_btn.clicked.connect(self.open_playback)
        top.addWidget(playback_btn)
        summary_btn = QPushButton(tr("summary"))
        summary_btn.clicked.connect(self.open_summary)
        top.addWidget(summary_btn)
        settings_btn = QPushButton(tr("settings"))
        settings_btn.clicked.connect(self.open_settings)
        top.addWidget(settings_btn)
        top.addStretch(1)
        root.addLayout(top)

        splitter = QSplitter(Qt.Horizontal)

        # 左侧：摄像头选择 + 存储信息
        left = QWidget()
        lv = QVBoxLayout(left)
        lv.addWidget(QLabel(tr("available_cams")))
        self.cam_list = QListWidget()
        self.cam_list.setMinimumWidth(240)
        lv.addWidget(self.cam_list, 1)
        refresh_btn = QPushButton(tr("refresh_cams"))
        refresh_btn.clicked.connect(self._refresh_cameras)
        lv.addWidget(refresh_btn)

        self.storage_label = QLabel(tr("storage") + "-")
        self.storage_label.setWordWrap(True)
        self.storage_label.setFrameShape(QFrame.StyledPanel)
        lv.addWidget(self.storage_label)

        self.web_label = QLabel(tr("web_label_off"))
        self.web_label.setWordWrap(True)
        self.web_label.setFrameShape(QFrame.StyledPanel)
        self.web_label.setTextInteractionFlags(Qt.TextSelectableByMouse)
        lv.addWidget(self.web_label)

        # 右侧：预览 + 事件状态
        right = QWidget()
        rv = QVBoxLayout(right)
        rv.addWidget(QLabel(tr("live_preview")))
        self.preview_scroll = QScrollArea()
        self.preview_scroll.setWidgetResizable(True)
        self.preview_container = QWidget()
        self.preview_grid = QGridLayout(self.preview_container)
        self.preview_grid.setAlignment(Qt.AlignTop | Qt.AlignLeft)
        self.preview_scroll.setWidget(self.preview_container)
        rv.addWidget(self.preview_scroll, 1)

        self.event_label = QLabel(tr("status_idle"))
        self.event_label.setFrameShape(QFrame.StyledPanel)
        self.event_label.setMinimumHeight(34)
        self.event_label.setWordWrap(True)
        rv.addWidget(self.event_label)

        splitter.addWidget(left)
        splitter.addWidget(right)
        splitter.setSizes([300, 880])
        root.addWidget(splitter, 1)

        self.preview_labels = {}

    # ---------- 托盘 ----------
    def _setup_tray(self):
        self.tray = QSystemTrayIcon(self.app_icon, self)
        self.tray.setToolTip(tr("tray_tooltip"))
        menu = QMenu()
        show_act = menu.addAction(tr("tray_show"))
        show_act.triggered.connect(self._show_from_tray)
        menu.addSeparator()
        self.tray_start_act = menu.addAction(tr("start_rec"))
        self.tray_start_act.triggered.connect(lambda: self.start_recording())
        self.tray_stop_act = menu.addAction(tr("stop_rec"))
        self.tray_stop_act.triggered.connect(self.stop_recording)
        self.tray_preview_act = menu.addAction(tr("preview"))
        self.tray_preview_act.triggered.connect(self._toggle_preview)
        menu.addSeparator()
        playback_act = menu.addAction(tr("playback"))
        playback_act.triggered.connect(self.open_playback)
        summary_act = menu.addAction(tr("summary"))
        summary_act.triggered.connect(self.open_summary)
        self.tray_web_act = menu.addAction(tr("tray_open_web"))
        self.tray_web_act.triggered.connect(self._open_web_ui)
        menu.addSeparator()
        quit_act = menu.addAction(tr("tray_quit"))
        quit_act.triggered.connect(self._quit_app)
        self.tray.setContextMenu(menu)
        self.tray.activated.connect(self._on_tray_activated)
        if QSystemTrayIcon.isSystemTrayAvailable():
            self.tray.show()
        self._sync_tray_state()

    def _on_tray_activated(self, reason):
        if reason in (QSystemTrayIcon.Trigger, QSystemTrayIcon.DoubleClick):
            self._show_from_tray()

    def _show_from_tray(self):
        self.show()
        self.setWindowState((self.windowState() & ~Qt.WindowMinimized) | Qt.WindowActive)
        self.raise_()
        self.activateWindow()

    def _quit_app(self):
        self._quitting = True
        self.stop_recording()
        self.stop_preview()
        self._stop_web()
        self.tray.hide()
        QApplication.instance().quit()

    def _sync_tray_state(self):
        recording = bool(self.recorders)
        previewing = bool(self.previewers)
        if hasattr(self, "tray_start_act"):
            self.tray_start_act.setEnabled(not recording)
            self.tray_stop_act.setEnabled(recording)
        if hasattr(self, "tray_preview_act"):
            self.tray_preview_act.setEnabled(not recording)
            self.tray_preview_act.setText(tr("stop_preview") if previewing else tr("preview"))
        if hasattr(self, "tray_web_act"):
            web_on = self.web is not None and self.web.running
            self.tray_web_act.setEnabled(web_on)

    # ---------- 摄像头 ----------
    def _refresh_cameras(self):
        self.cam_list.clear()
        cams = enumerate_cameras()
        with self._state_lock:
            self.cameras = cams
        saved = set(self.cfg.get("selected_cameras"))
        for cam in self.cameras:
            item = QListWidgetItem(f"{cam['name']}　{cam['width']}×{cam['height']}")
            item.setData(Qt.UserRole, cam["index"])
            item.setFlags(item.flags() | Qt.ItemIsUserCheckable)
            checked = cam["index"] in saved if saved else True
            item.setCheckState(Qt.Checked if checked else Qt.Unchecked)
            self.cam_list.addItem(item)
        if not self.cameras:
            self.event_label.setText(tr("no_cameras"))

    def _selected_indices(self):
        result = []
        for i in range(self.cam_list.count()):
            item = self.cam_list.item(i)
            if item.checkState() == Qt.Checked:
                result.append(item.data(Qt.UserRole))
        self.cfg.set("selected_cameras", result)
        return result

    def _web_select_cameras(self, ids):
        ids = set(int(i) for i in ids)
        self.cfg.set("selected_cameras", sorted(ids))
        for i in range(self.cam_list.count()):
            item = self.cam_list.item(i)
            cid = item.data(Qt.UserRole)
            item.setCheckState(Qt.Checked if cid in ids else Qt.Unchecked)

    def _web_start_recording(self, ids):
        self.start_recording(indices=ids, interactive=False)

    # ---------- 录制 ----------
    def _ensure_detector(self, interactive=True):
        if self.detector is not None:
            return True
        need = bool(self.cfg.get("detection_enabled")) or bool(self.cfg.get("risk_enabled"))
        if not need:
            return True
        try:
            model_path = config.resource_path("assets/yolov8n.onnx")
            self.detector = Detector(model_path, conf=self.cfg.get("yolo_conf"),
                                     nms=self.cfg.get("yolo_nms"))
            return True
        except Exception as e:
            if interactive:
                QMessageBox.warning(self, tr("msg_model_fail"),
                                    tr("msg_model_fail_body", e=e))
            self.detector = None
            return True

    def start_recording(self, indices=None, interactive=True):
        if indices is None:
            indices = self._selected_indices()
        indices = [int(i) for i in indices]
        if not indices:
            if interactive:
                QMessageBox.information(self, tr("msg_tip"), tr("msg_select_cam"))
            return
        if self.recorders:
            if interactive:
                QMessageBox.information(self, tr("msg_tip"), tr("msg_recording_now"))
            return
        if self.previewers:
            self.stop_preview()

        storage_dir = self.cfg.get("storage_dir")
        try:
            os.makedirs(storage_dir, exist_ok=True)
        except Exception as e:
            if interactive:
                QMessageBox.warning(self, tr("msg_tip"), tr("msg_mkdir_fail", e=e))
            return

        self.event_label.setText(tr("status_starting"))
        QApplication.processEvents()

        self._ensure_detector(interactive=interactive)

        self.stop_event = threading.Event()
        on_frame = lambda cid, frame: self._on_recorder_frame(cid, frame)

        for cid in indices:
            rec = Recorder(
                cid, self.cfg, self.db, self.detector, self.stop_event,
                on_frame=on_frame,
                on_event=lambda c, d: self.bridge.event.emit(c, d),
                on_segment=lambda c, d: self.bridge.segment.emit(c, d),
                on_error=lambda c, msg: self.bridge.error.emit(c, msg),
            )
            self.recorders[cid] = rec
            rec.start()

        with self._state_lock:
            self._recording_ids = set(indices)

        self._build_previews(indices)
        self.start_btn.setEnabled(False)
        self.stop_btn.setEnabled(True)
        self.event_label.setText(tr("status_recording"))
        self._update_storage_info()
        self._sync_tray_state()

    def stop_recording(self):
        if self.stop_event is not None:
            self.stop_event.set()
        for rec in list(self.recorders.values()):
            rec.join(timeout=5)
        self.recorders.clear()
        self.stop_event = None
        with self._state_lock:
            self._recording_ids = set()
        self._clear_previews()
        self.start_btn.setEnabled(True)
        self.stop_btn.setEnabled(False)
        self.event_label.setText(tr("status_stopped"))
        self._update_storage_info()
        self._sync_tray_state()

    def _toggle_preview(self):
        if self.previewers:
            self.stop_preview()
        else:
            self.start_preview()

    def _web_start_preview(self, ids):
        self.start_preview(indices=ids, interactive=False)

    def start_preview(self, indices=None, interactive=True):
        if indices is None:
            indices = self._selected_indices()
        indices = [int(i) for i in indices]
        if not indices:
            if interactive:
                QMessageBox.information(self, tr("msg_tip"), tr("msg_select_cam"))
            return
        if self.recorders:
            if interactive:
                QMessageBox.information(self, tr("msg_tip"), tr("msg_stop_first"))
            return
        if self.previewers:
            if interactive:
                QMessageBox.information(self, tr("msg_tip"), tr("msg_previewing"))
            return

        self.preview_stop_event = threading.Event()
        for cid in indices:
            pv = Previewer(
                cid, self.cfg, self.preview_stop_event,
                on_frame=lambda c, f: self._on_preview_frame(c, f),
                on_error=lambda c, msg: self.bridge.preview_error.emit(c, msg),
            )
            self.previewers[cid] = pv
            pv.start()

        with self._state_lock:
            self._previewing_ids = set(indices)

        self._build_previews(indices, force=True)
        self.event_label.setText(tr("status_previewing"))
        self._sync_preview_buttons()
        self._sync_tray_state()

    def stop_preview(self):
        if self.preview_stop_event is not None:
            self.preview_stop_event.set()
        for pv in list(self.previewers.values()):
            pv.join(timeout=5)
        self.previewers.clear()
        self.preview_stop_event = None
        with self._state_lock:
            self._previewing_ids = set()
        self._clear_previews()
        self.event_label.setText(tr("status_preview_stopped"))
        self._sync_preview_buttons()
        self._sync_tray_state()

    def _sync_preview_buttons(self):
        previewing = bool(self.previewers)
        recording = bool(self.recorders)
        self.preview_btn.setText(tr("stop_preview") if previewing else tr("preview"))
        self.preview_btn.setEnabled(not recording)

    def _build_previews(self, indices, force=False):
        self._clear_previews()
        if not force and not self.cfg.get("preview_enabled"):
            lbl = QLabel(tr("preview_closed"))
            lbl.setAlignment(Qt.AlignCenter)
            self.preview_grid.addWidget(lbl, 0, 0)
            return
        cols = 3
        for n, cid in enumerate(indices):
            lbl = QLabel(tr("cam_starting", id=cid))
            lbl.setAlignment(Qt.AlignCenter)
            lbl.setFixedSize(320, 240)
            lbl.setStyleSheet("background:#000000;color:#aaaaaa;border:1px solid #444;")
            self.preview_grid.addWidget(lbl, n // cols, n % cols)
            self.preview_labels[cid] = lbl

    def _clear_previews(self):
        while self.preview_grid.count():
            item = self.preview_grid.takeAt(0)
            w = item.widget()
            if w is not None:
                w.deleteLater()
        self.preview_labels = {}

    # ---------- 信号槽 ----------
    def _on_recorder_frame(self, camera_id, frame):
        if self.cfg.get("preview_enabled"):
            self.bridge.preview.emit(camera_id, frame)
        if self.web is not None and self.web.running:
            self.frame_hub.put(camera_id, frame)

    def _on_preview_frame(self, camera_id, frame):
        self.bridge.preview.emit(camera_id, frame)
        if self.web is not None and self.web.running:
            self.frame_hub.put(camera_id, frame)

    def _on_preview(self, camera_id, frame):
        lbl = self.preview_labels.get(camera_id)
        if lbl is None:
            return
        try:
            qimg = _bgr_to_qimage(frame)
            pix = QPixmap.fromImage(qimg)
            lbl.setPixmap(pix.scaled(lbl.size(), Qt.KeepAspectRatio,
                                     Qt.SmoothTransformation))
        except Exception:
            pass

    def _on_event(self, camera_id, ev):
        from datetime import datetime
        t = datetime.fromtimestamp(ev["ts"]).strftime("%H:%M:%S")
        self.event_label.setText(tr("recent_event", t=t, id=camera_id, label=ev["label"]))

    def _on_segment(self, camera_id, seg):
        self._update_storage_info()

    def _on_error(self, camera_id, msg):
        self.event_label.setText(tr("cam_event", id=camera_id, msg=msg))
        if camera_id in self.recorders:
            self.recorders.pop(camera_id, None)
        self._sync_tray_state()

    def _on_preview_error(self, camera_id, msg):
        self.event_label.setText(tr("cam_event", id=camera_id, msg=msg))
        if camera_id in self.previewers:
            self.previewers.pop(camera_id, None)
        if not self.previewers:
            self._clear_previews()
            self.preview_stop_event = None
            with self._state_lock:
                self._previewing_ids = set()
        self._sync_preview_buttons()
        self._sync_tray_state()

    # ---------- 其他 ----------
    def _update_storage_info(self):
        d = self.cfg.get("storage_dir")
        limit = int(self.cfg.get("storage_limit_mb"))
        try:
            used = storage.total_video_size(d)
        except Exception:
            used = 0
        self.storage_label.setText(
            tr("storage_info", dir=d, used=round(used / 1024 / 1024, 1), limit=limit)
        )

    # ---------- 局域网后台 ----------
    def web_status(self):
        with self._state_lock:
            cams = [dict(c) for c in self.cameras]
            recording_ids = set(self._recording_ids)
            previewing_ids = set(self._previewing_ids)
        selected = set(self.cfg.get("selected_cameras") or [])
        cam_list = []
        for cam in cams:
            cid = cam["index"]
            cam_list.append({
                "index": cid, "name": cam["name"], "width": cam["width"],
                "height": cam["height"], "fps": cam["fps"],
                "selected": cid in selected,
                "recording": cid in recording_ids,
                "previewing": cid in previewing_ids,
            })
        d = self.cfg.get("storage_dir")
        limit = int(self.cfg.get("storage_limit_mb"))
        try:
            used = storage.total_video_size(d)
        except Exception:
            used = 0
        web_on = self.web is not None and self.web.running
        return {
            "recording": bool(recording_ids),
            "recording_cameras": sorted(recording_ids),
            "previewing": bool(previewing_ids),
            "previewing_cameras": sorted(previewing_ids),
            "cameras": cam_list,
            "storage": {
                "dir": d,
                "used_bytes": used,
                "used_mb": round(used / 1048576, 1),
                "limit_mb": limit,
            },
            "web": {
                "enabled": web_on,
                "port": self.web.port if self.web else 0,
                "ip": self.web.lan_ip if self.web else webserver.get_lan_ip(),
            },
        }

    def _start_web(self):
        if self.web is None:
            self.web = webserver.WebBackend(self.cfg, self.db, self.frame_hub,
                                            self.web_bridge, self.web_status)
        ok = self.web.start()
        if ok:
            self._web_port_applied = int(self.cfg.get("web_port") or 8000)
            self._web_password_applied = str(self.cfg.get("web_password") or "")
        return ok

    def _stop_web(self):
        if self.web is not None:
            self.web.stop()

    def _web_settings_changed(self):
        if self.web is None or not self.web.running:
            return False
        return (
            self._web_port_applied != int(self.cfg.get("web_port") or 8000)
            or self._web_password_applied != str(self.cfg.get("web_password") or "")
        )

    def apply_web_server(self, interactive=False):
        if bool(self.cfg.get("web_enabled")):
            if self._web_settings_changed():
                self._stop_web()
            ok = self._start_web()
            if ok:
                self._update_web_label()
                self._sync_tray_state()
                if interactive:
                    self._notify_web_url()
            elif interactive:
                err = self.web.error if self.web else tr("unknown_error")
                QMessageBox.warning(self, tr("msg_web_fail"),
                                    tr("msg_web_fail_body",
                                       port=self.cfg.get("web_port"), err=err))
        else:
            self._stop_web()
            self._update_web_label()
            self._sync_tray_state()

    def _update_web_label(self):
        if self.web is not None and self.web.running:
            url = f"http://{self.web.lan_ip}:{self.web.port}"
            self.web_label.setText(tr("web_label_on", url=url))
        else:
            self.web_label.setText(tr("web_label_off"))

    def _notify_web_url(self):
        if self.web is not None and self.web.running:
            url = f"http://{self.web.lan_ip}:{self.web.port}"
            if self.tray is not None:
                self.tray.showMessage(tr("web_toast_title"),
                                      tr("web_toast_body", url=url),
                                      QSystemTrayIcon.Information, 5000)

    def _open_web_ui(self):
        if self.web is not None and self.web.running:
            webbrowser.open(f"http://{self.web.lan_ip}:{self.web.port}")

    def open_playback(self):
        dlg = PlaybackDialog(self.db, self)
        dlg.refresh_segments()
        dlg.exec()

    def open_summary(self):
        text = summarize(self.db, span=self.cfg.get("summary_span"))
        box = QMessageBox(self)
        box.setWindowTitle(tr("summary"))
        box.setIcon(QMessageBox.Information)
        box.setText(text)
        box.setDetailedText(text)
        box.exec()

    def open_settings(self):
        dlg = SettingsDialog(self.cfg, self)
        if dlg.exec() == QDialog.Accepted:
            if self.detector is not None:
                self.detector.set_thresholds(conf=self.cfg.get("yolo_conf"))
            self._update_storage_info()

    def closeEvent(self, event: QCloseEvent):
        if self._quitting or not QSystemTrayIcon.isSystemTrayAvailable():
            self.stop_recording()
            event.accept()
        else:
            event.ignore()
            self.hide()
            if not self._tray_notice_shown:
                self.tray.showMessage(
                    tr("tray_minimized_title"),
                    tr("tray_minimized_body"),
                    QSystemTrayIcon.Information, 3000,
                )
                self._tray_notice_shown = True


def run_selftest():
    """无界面自检：模型加载→摄像头→录制→分段→事件，结果写入临时文件。"""
    import tempfile
    import time as _time
    import MonitorCam.config as _cfgmod

    out = os.path.join(tempfile.gettempdir(), "monitorcam_selftest_result.txt")
    lines = []
    ok = True
    try:
        tmp = tempfile.mkdtemp(prefix="monitorcam_selftest_")
        _cfgmod.app_data_dir = lambda: tmp
        from .config import Config
        from .database import DB
        from .detector import Detector
        from .camera import Recorder, enumerate_cameras
        from . import storage

        cfg = Config()
        cfg.data["storage_dir"] = os.path.join(tmp, "videos")
        cfg.data["segment_minutes"] = 0.05
        cfg.data["detection_enabled"] = True
        cfg.data["detect_fps"] = 2
        cfg.data["motion_enabled"] = True
        cfg.data["preview_enabled"] = False

        db = DB()
        cams = enumerate_cameras()
        lines.append(f"cameras={len(cams)}")
        if not cams:
            lines.append("NO_CAMERA")
            ok = False
        else:
            det = Detector(_cfgmod.resource_path("assets/yolov8n.onnx"),
                           conf=0.4, nms=0.45)
            lines.append("model_loaded=OK")
            events = []
            stop = threading.Event()
            rec = Recorder(cams[0]["index"], cfg, db, det, stop,
                           on_event=lambda cid, d: events.append(d))
            rec.start()
            _time.sleep(6)
            stop.set()
            rec.join(timeout=10)
            segs = db.segments()
            lines.append(f"segments={len(segs)}")
            if not segs:
                lines.append("NO_SEGMENT")
                ok = False
            else:
                sizes = [s["size"] for s in segs]
                lines.append(f"segment_sizes={sizes}")
                if max(sizes) < 1000:
                    lines.append("SEGMENT_TOO_SMALL")
                    ok = False
            lines.append(f"events={len(events)}")
            lines.append(f"storage_total={storage.total_video_size(cfg.data['storage_dir'])}")

        # 可疑行为规则自检（无需摄像头/界面）
        try:
            from .risk import RiskScorer
            now = 1000.0
            rs = RiskScorer(cfg)
            none_res = rs.evaluate([], 640, 480, now)
            close = {"label": "person", "conf": 0.9, "box": (100, 50, 540, 470)}
            r_close = rs.evaluate([close], 640, 480, now)
            rs2 = RiskScorer(cfg)
            far = {"label": "person", "conf": 0.9, "box": (200, 300, 440, 470)}
            rs2.evaluate([far], 640, 480, now)
            r_linger = rs2.evaluate([far], 640, 480, now + 20)
            risk_ok = (none_res is None and r_close is not None
                       and r_linger is not None and r_linger["label"] == tr("risk_linger"))
            lines.append("risk_ok=" + ("1" if risk_ok else "0"))
            if not risk_ok:
                ok = False
        except Exception as e:
            lines.append(f"risk_exc={e}")
            ok = False

        # 局域网后台自检（无需摄像头/界面）
        try:
            from .framehub import FrameHub
            from .webserver import WebBackend

            class _Sig:
                def __init__(self):
                    self.calls = []
                def emit(self, *a):
                    self.calls.append(a)

            class _Br:
                def __init__(self):
                    self.start_requested = _Sig()
                    self.stop_requested = _Sig()
                    self.select_requested = _Sig()
                    self.refresh_requested = _Sig()

            import socket as _sock
            s = _sock.socket()
            s.bind(("127.0.0.1", 0))
            wport = s.getsockname()[1]
            s.close()

            class _WCfg:
                def get(self, key, default=None):
                    return wport if key == "web_port" else default

            hub = FrameHub()
            be = WebBackend(_WCfg(), db, hub, _Br(),
                            lambda: {"recording": False, "cameras": [],
                                     "storage": {}, "web": {}})
            if be.start():
                import urllib.request as _ur
                with _ur.urlopen(f"http://127.0.0.1:{wport}/", timeout=5) as rr:
                    page = rr.read().decode("utf-8", "ignore")
                be.stop()
                web_ok = "MonitorCam" in page
                lines.append("web_ok=" + ("1" if web_ok else "0"))
                if not web_ok:
                    ok = False
            else:
                lines.append("web_start_failed")
                ok = False
        except Exception as e:
            lines.append(f"web_exc={e}")
            ok = False
    except Exception as e:
        lines.append(f"EXC={e}")
        ok = False

    lines.append("RESULT=" + ("OK" if ok else "FAIL"))
    try:
        with open(out, "w", encoding="utf-8") as f:
            f.write("\n".join(lines))
    except Exception:
        pass


def main():
    if "--selftest" in sys.argv:
        run_selftest()
        return
    app = QApplication(sys.argv)
    app.setApplicationName("MonitorCam")
    win = MainWindow()
    if "--tray" in sys.argv:
        if QSystemTrayIcon.isSystemTrayAvailable():
            win.tray.showMessage(tr("tray_minimized_title"), tr("tray_started"),
                                 QSystemTrayIcon.Information, 2500)
    else:
        win.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
