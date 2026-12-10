"""视频回放窗口：内置播放器 + 时间轴事件醒目标记。"""
import os
import subprocess
import time
from datetime import datetime

import cv2
from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QImage, QPixmap, QPainter, QColor, QPen
from PySide6.QtWidgets import (
    QDialog, QHBoxLayout, QVBoxLayout, QListWidget, QListWidgetItem,
    QLabel, QSlider, QPushButton, QComboBox, QTableWidget, QTableWidgetItem,
    QHeaderView, QSplitter, QWidget, QAbstractItemView, QMessageBox, QCheckBox,
)
from .i18n import tr


def _fmt_size(n):
    if n >= 1024 * 1024:
        return f"{n / 1024 / 1024:.1f} MB"
    if n >= 1024:
        return f"{n / 1024:.0f} KB"
    return f"{n} B"


class MarkerBar(QWidget):
    """进度条上方的事件刻度：异动红色、检测蓝色，支持点击跳转。"""

    marker_clicked = Signal(int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.markers = []      # [(fraction, frame_index, kind), ...]
        self.position = 0.0
        self.setMinimumHeight(22)
        self.setMaximumHeight(26)

    def set_markers(self, markers):
        self.markers = list(markers)
        self.update()

    def set_position(self, frac):
        self.position = frac
        self.update()

    def mousePressEvent(self, event):
        if not self.markers or self.width() <= 0:
            return
        x = event.position().x()
        frac = x / max(1, self.width() - 1)
        best = None
        best_dist = 1e9
        for m, frame, _kind in self.markers:
            d = abs(m - frac)
            if d < best_dist:
                best_dist = d
                best = frame
        if best is not None and best_dist <= 0.025:
            self.marker_clicked.emit(int(best))

    def paintEvent(self, _e):
        p = QPainter(self)
        w = self.width()
        h = self.height()
        p.fillRect(self.rect(), QColor("#1e1e1e"))
        mid = h // 2
        p.setPen(QPen(QColor("#444444"), 1))
        p.drawLine(0, mid, w, mid)
        for m, _frame, kind in self.markers:
            if kind == "motion":
                color = QColor("#ff3b30")
            elif kind == "detection":
                color = QColor("#2f80ed")
            else:
                color = QColor("#ff9500")
            p.setPen(QPen(color, 2))
            x = int(m * (w - 1))
            p.drawLine(x, 3, x, h - 3)
        if self.position > 0:
            p.setPen(QPen(QColor("#ffffff"), 1))
            x = int(self.position * (w - 1))
            p.drawLine(x, 0, x, h - 1)
        p.end()


class PlaybackDialog(QDialog):
    def __init__(self, db, parent=None):
        super().__init__(parent)
        self.db = db
        self.cap = None
        self.segment = None
        self.fps = 20.0
        self.total_frames = 0
        self.current_frame = 0
        self.playing = False
        self.speed = 1.0
        self.play_start_time = 0.0
        self.play_start_frame = 0
        self.event_frames = []
        self.all_events = []
        self.all_labels = []
        self.checked_types = {"motion": True, "detection": True, "risk": True}
        self.checked_labels = {}

        self.setWindowTitle(tr("playback_title"))
        self.resize(1080, 640)
        self._build_ui()

        self.timer = QTimer(self)
        self.timer.timeout.connect(self._tick)
        self.timer.start(33)

    def _build_ui(self):
        root = QHBoxLayout(self)

        # 左：分段列表
        left = QVBoxLayout()
        left.addWidget(QLabel(tr("segments")))
        self.seg_list = QListWidget()
        self.seg_list.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.seg_list.currentItemChanged.connect(self._on_segment_changed)
        left.addWidget(self.seg_list, 1)

        batch_row = QHBoxLayout()
        select_all_btn = QPushButton(tr("select_all"))
        select_all_btn.clicked.connect(self._select_all_segments)
        batch_row.addWidget(select_all_btn)
        select_none_btn = QPushButton(tr("select_none"))
        select_none_btn.clicked.connect(self._select_none_segments)
        batch_row.addWidget(select_none_btn)
        delete_sel_btn = QPushButton(tr("delete_selected"))
        delete_sel_btn.setStyleSheet("color:#d93025;")
        delete_sel_btn.clicked.connect(self._delete_selected)
        batch_row.addWidget(delete_sel_btn)
        left.addLayout(batch_row)

        # 右：播放区
        right = QVBoxLayout()
        self.video_label = QLabel(tr("select_segment"))
        self.video_label.setAlignment(Qt.AlignCenter)
        self.video_label.setMinimumSize(640, 360)
        self.video_label.setStyleSheet("background:#000000;color:#888888;")
        right.addWidget(self.video_label, 1)

        self.marker_bar = MarkerBar()
        self.marker_bar.marker_clicked.connect(self._seek_frame)
        right.addWidget(self.marker_bar)

        self.slider = QSlider(Qt.Horizontal)
        self.slider.setRange(0, 0)
        self.slider.sliderMoved.connect(self._on_slider_moved)
        right.addWidget(self.slider)

        controls = QHBoxLayout()
        self.play_btn = QPushButton(tr("play"))
        self.play_btn.clicked.connect(self._toggle_play)
        controls.addWidget(self.play_btn)
        stop_btn = QPushButton(tr("stop"))
        stop_btn.clicked.connect(self._stop)
        controls.addWidget(stop_btn)
        prev_btn = QPushButton(tr("prev_frame"))
        prev_btn.clicked.connect(lambda: self._seek_frame(self.current_frame - 1))
        controls.addWidget(prev_btn)
        next_btn = QPushButton(tr("next_frame"))
        next_btn.clicked.connect(lambda: self._seek_frame(self.current_frame + 1))
        controls.addWidget(next_btn)
        controls.addWidget(QLabel(tr("speed_label")))
        self.speed_box = QComboBox()
        for t, v in [("0.5x", 0.5), ("1x", 1.0), ("2x", 2.0), ("4x", 4.0)]:
            self.speed_box.addItem(t, v)
        self.speed_box.currentIndexChanged.connect(
            lambda _i: setattr(self, "speed", self.speed_box.currentData()))
        controls.addWidget(self.speed_box)
        controls.addSpacing(16)
        self.open_folder_btn = QPushButton(tr("open_folder"))
        self.open_folder_btn.clicked.connect(self._open_folder)
        controls.addWidget(self.open_folder_btn)
        self.delete_btn = QPushButton(tr("delete_segment"))
        self.delete_btn.setStyleSheet("color:#d93025;")
        self.delete_btn.clicked.connect(self._delete_segment)
        controls.addWidget(self.delete_btn)
        controls.addStretch(1)
        right.addLayout(controls)

        # 筛选：类型 + 标签
        self.filter_box = QWidget()
        fv = QVBoxLayout(self.filter_box)
        fv.setContentsMargins(0, 0, 0, 0)
        type_row = QHBoxLayout()
        type_row.addWidget(QLabel(tr("filter_type")))
        self.type_check_motion = QCheckBox(tr("kind_motion"))
        self.type_check_motion.setChecked(True)
        self.type_check_motion.toggled.connect(
            lambda c: self._on_type_toggled("motion", c))
        type_row.addWidget(self.type_check_motion)
        self.type_check_detect = QCheckBox(tr("kind_detection"))
        self.type_check_detect.setChecked(True)
        self.type_check_detect.toggled.connect(
            lambda c: self._on_type_toggled("detection", c))
        type_row.addWidget(self.type_check_detect)
        self.type_check_risk = QCheckBox(tr("kind_risk"))
        self.type_check_risk.setChecked(True)
        self.type_check_risk.toggled.connect(
            lambda c: self._on_type_toggled("risk", c))
        type_row.addWidget(self.type_check_risk)
        type_row.addStretch(1)
        fv.addLayout(type_row)
        label_row = QHBoxLayout()
        label_row.addWidget(QLabel(tr("filter_label")))
        self.label_filter_layout = QHBoxLayout()
        label_row.addLayout(self.label_filter_layout, 1)
        fv.addLayout(label_row)
        right.addWidget(self.filter_box)

        self.event_table = QTableWidget(0, 4)
        self.event_table.setHorizontalHeaderLabels(
            [tr("col_time"), tr("col_type"), tr("col_label"), tr("col_conf")])
        self.event_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.event_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.event_table.setMaximumHeight(150)
        self.event_table.cellClicked.connect(self._on_event_cell_clicked)
        right.addWidget(self.event_table)

        splitter = QSplitter(Qt.Horizontal)
        left_widget = QWidget()
        left_widget.setLayout(left)
        right_widget = QWidget()
        right_widget.setLayout(right)
        splitter.addWidget(left_widget)
        splitter.addWidget(right_widget)
        splitter.setSizes([320, 760])
        root.addWidget(splitter)

    # ---------- 列表 ----------
    def refresh_segments(self):
        self.seg_list.clear()
        for seg in self.db.segments(order_desc=True, limit=500):
            start = datetime.fromtimestamp(seg["start_time"]).strftime("%m-%d %H:%M:%S")
            flag = "⚠ " if seg.get("has_risk") else ""
            text = f"{flag}{seg['camera_name']}  {start}  {_fmt_size(seg['size'])}"
            item = QListWidgetItem(text)
            item.setData(Qt.UserRole, seg)
            self.seg_list.addItem(item)

    def _select_all_segments(self):
        self.seg_list.selectAll()

    def _select_none_segments(self):
        self.seg_list.clearSelection()

    def _delete_selected(self):
        items = self.seg_list.selectedItems()
        if not items:
            QMessageBox.information(self, tr("msg_tip"), tr("select_hint"))
            return
        ret = QMessageBox.question(
            self, tr("delete_title"),
            tr("delete_confirm_many", n=len(items)),
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No,
        )
        if ret != QMessageBox.Yes:
            return

        paths = []
        for item in items:
            seg = item.data(Qt.UserRole)
            if seg:
                paths.append(seg["path"])

        current_path = self.segment["path"] if self.segment else None
        if current_path in paths:
            self.playing = False
            self._close_cap()
            self.segment = None
            self.event_frames = []
            self.all_events = []
            self.all_labels = []
            self.checked_labels = {}
            self._rebuild_label_filters()
            self.marker_bar.set_markers([])
            self.marker_bar.set_position(0.0)
            self.slider.setRange(0, 0)
            self.video_label.setPixmap(QPixmap())
            self.video_label.setText(tr("deleted_selected"))

        errors = []
        for path in paths:
            try:
                if os.path.exists(path):
                    os.remove(path)
            except Exception as e:
                errors.append(f"{os.path.basename(path)}：{e}")
            self.db.delete_segment_by_path(path)

        self.refresh_segments()
        if errors:
            QMessageBox.warning(self, tr("partial_delete_fail"), "\n".join(errors))
        if self.seg_list.count() > 0:
            self.seg_list.setCurrentRow(0)

    def _on_segment_changed(self, current, _prev):
        if current is None:
            return
        self._open_segment(current.data(Qt.UserRole))

    def _open_segment(self, seg):
        self._close_cap()
        self.segment = seg
        path = seg["path"]
        self.cap = cv2.VideoCapture(path)
        if not self.cap.isOpened():
            self.video_label.setText(tr("cannot_open"))
            return
        self.fps = seg.get("fps") or self.cap.get(cv2.CAP_PROP_FPS) or 20.0
        if self.fps <= 0:
            self.fps = 20.0
        total = seg.get("frames") or int(self.cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
        if total <= 0:
            total = int(self.cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
        self.total_frames = max(1, int(total))
        self.slider.setRange(0, self.total_frames - 1)

        events = self.db.events_for_segment(path)
        self.all_events = []

        def _type_key(kind):
            if kind == "motion":
                return "motion"
            if kind == "risk":
                return "risk"
            return "detection"

        for e in events:
            self.all_events.append(dict(e, type_key=_type_key(e["kind"])))

        # 重置筛选状态（先阻塞信号，避免设置勾选时触发重绘）
        self.checked_types = {"motion": True, "detection": True, "risk": True}
        self.type_check_motion.blockSignals(True)
        self.type_check_motion.setChecked(True)
        self.type_check_motion.blockSignals(False)
        self.type_check_detect.blockSignals(True)
        self.type_check_detect.setChecked(True)
        self.type_check_detect.blockSignals(False)
        self.type_check_risk.blockSignals(True)
        self.type_check_risk.setChecked(True)
        self.type_check_risk.blockSignals(False)

        self.checked_labels = {}
        self.all_labels = []
        seen = set()
        for e in self.all_events:
            lbl = e["label"]
            if lbl not in seen:
                seen.add(lbl)
                self.all_labels.append((lbl, e["type_key"]))
                self.checked_labels[lbl] = True

        self._rebuild_label_filters()
        self._apply_filter()
        self._seek_frame(0)

    # ---------- 筛选 ----------
    def _clear_layout(self, layout):
        while layout.count():
            item = layout.takeAt(0)
            w = item.widget()
            if w is not None:
                w.deleteLater()

    def _rebuild_label_filters(self):
        self._clear_layout(self.label_filter_layout)
        for label, type_key in self.all_labels:
            if not self.checked_types.get(type_key, True):
                continue
            cb = QCheckBox(label)
            cb.setChecked(self.checked_labels.get(label, True))
            cb.toggled.connect(lambda checked, l=label: self._on_label_toggled(l, checked))
            self.label_filter_layout.addWidget(cb)
        self.label_filter_layout.addStretch(1)

    def _on_type_toggled(self, type_key, checked):
        self.checked_types[type_key] = checked
        self._rebuild_label_filters()
        self._apply_filter()

    def _on_label_toggled(self, label, checked):
        self.checked_labels[label] = checked
        self._apply_filter()

    def _apply_filter(self):
        vis = [e for e in self.all_events
               if self.checked_types.get(e["type_key"], True)
               and self.checked_labels.get(e["label"], True)]
        markers = [(min(1.0, e["frame_index"] / self.total_frames),
                    e["frame_index"], e["kind"]) for e in vis]
        self.marker_bar.set_markers(markers)
        self.event_frames = [e["frame_index"] for e in vis]

        self.event_table.setRowCount(0)
        for e in vis:
            t = datetime.fromtimestamp(e["ts"]).strftime("%H:%M:%S")
            row = self.event_table.rowCount()
            self.event_table.insertRow(row)
            kind = {"motion": tr("kind_motion"), "detection": tr("kind_detection"),
                    "risk": tr("kind_risk")}.get(e["kind"], e["kind"])
            conf = f"{e['confidence']:.2f}" if e["confidence"] else "-"
            for col, val in enumerate([t, kind, e["label"], conf]):
                self.event_table.setItem(row, col, QTableWidgetItem(str(val)))

    # ---------- 播放控制 ----------
    def _toggle_play(self):
        if self.cap is None:
            return
        if self.playing:
            self.playing = False
            self.play_btn.setText(tr("play"))
        else:
            if self.current_frame >= self.total_frames - 1:
                self._seek_frame(0)
            self.playing = True
            self.play_start_time = time.time()
            self.play_start_frame = self.current_frame
            self.play_btn.setText(tr("pause"))

    def _stop(self):
        self.playing = False
        self.play_btn.setText(tr("play"))
        if self.cap is not None:
            self._seek_frame(0)

    def _tick(self):
        if not self.playing or self.cap is None:
            return
        elapsed = time.time() - self.play_start_time
        target = self.play_start_frame + elapsed * self.fps * self.speed
        if target >= self.total_frames - 1:
            self._seek_frame(self.total_frames - 1)
            self.playing = False
            self.play_btn.setText(tr("play"))
        else:
            self._seek_frame(target)

    def _on_slider_moved(self, value):
        self._seek_frame(value)

    def _seek_frame(self, frame):
        if self.cap is None:
            return
        self.current_frame = max(0, min(self.total_frames - 1, int(frame)))
        self.cap.set(cv2.CAP_PROP_POS_FRAMES, self.current_frame)
        ok, img = self.cap.read()
        if ok:
            self._show_frame(img)
        self.slider.blockSignals(True)
        self.slider.setValue(self.current_frame)
        self.slider.blockSignals(False)
        self.marker_bar.set_position(self.current_frame / max(1, self.total_frames))

    def _show_frame(self, img_bgr):
        rgb = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2RGB)
        h, w, _ = rgb.shape
        qimg = QImage(rgb.data, w, h, 3 * w, QImage.Format_RGB888).copy()
        pix = QPixmap.fromImage(qimg)
        self.video_label.setPixmap(
            pix.scaled(self.video_label.size(), Qt.KeepAspectRatio, Qt.SmoothTransformation)
        )

    def _on_event_cell_clicked(self, row, _col):
        if 0 <= row < len(self.event_frames):
            self._seek_frame(self.event_frames[row])

    def _open_folder(self):
        if not self.segment:
            return
        path = self.segment["path"]
        folder = os.path.dirname(path)
        if not os.path.isdir(folder):
            QMessageBox.information(self, tr("msg_tip"), tr("folder_gone"))
            return
        try:
            if os.path.exists(path):
                # /select 与路径分开传参，才能正确处理含空格/中文的路径
                subprocess.Popen(["explorer", "/select,", os.path.normpath(path)])
            else:
                os.startfile(folder)
        except Exception:
            try:
                os.startfile(folder)
            except Exception as e:
                QMessageBox.warning(self, tr("open_fail"), str(e))

    def _delete_segment(self):
        if not self.segment:
            return
        path = self.segment["path"]
        ret = QMessageBox.question(
            self, tr("delete_title"),
            tr("delete_confirm_one", name=os.path.basename(path)),
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No,
        )
        if ret != QMessageBox.Yes:
            return
        self.playing = False
        self._close_cap()
        try:
            if os.path.exists(path):
                os.remove(path)
        except Exception as e:
            QMessageBox.warning(self, tr("delete_fail"), str(e))
        self.db.delete_segment_by_path(path)
        self.segment = None
        self.event_frames = []
        self.all_events = []
        self.all_labels = []
        self.checked_labels = {}
        self._rebuild_label_filters()
        self.marker_bar.set_markers([])
        self.marker_bar.set_position(0.0)
        self.slider.setRange(0, 0)
        self.video_label.setPixmap(QPixmap())
        self.video_label.setText(tr("deleted_one"))
        self.refresh_segments()
        if self.seg_list.count() > 0:
            self.seg_list.setCurrentRow(0)

    def _close_cap(self):
        if self.cap is not None:
            try:
                self.cap.release()
            except Exception:
                pass
            self.cap = None

    def closeEvent(self, event):
        self.playing = False
        self._close_cap()
        super().closeEvent(event)
