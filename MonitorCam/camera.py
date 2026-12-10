"""摄像头枚举与录像线程（多路并行、自动分段、叠加标记）。"""
import os
import tempfile
import threading
import time
from datetime import datetime

import cv2
import numpy as np

from . import storage
from .detector import MotionDetector, class_zh
from .risk import RiskScorer
from .i18n import tr

RES_MAP = {"native": None, "1280x720": (1280, 720), "640x480": (640, 480)}
CODECS = [("avc1", ".mp4"), ("mp4v", ".mp4"), ("MJPG", ".avi"), ("XVID", ".avi")]
_CODEC_CACHE = {}


def enumerate_cameras(max_index=8):
    """返回可用摄像头列表 [{index, name, width, height, fps}]。"""
    cams = []
    for i in range(max_index):
        cap = cv2.VideoCapture(i, cv2.CAP_DSHOW)
        if not cap.isOpened():
            cap.release()
            continue
        w = cap.get(cv2.CAP_PROP_FRAME_WIDTH)
        h = cap.get(cv2.CAP_PROP_FRAME_HEIGHT)
        fps = cap.get(cv2.CAP_PROP_FPS)
        ok, _ = cap.read()
        cap.release()
        if not ok:
            continue
        cams.append({
            "index": i,
            "name": tr("cam_name", i=i),
            "width": int(w or 0),
            "height": int(h or 0),
            "fps": float(fps) if fps and fps > 0 else 0.0,
        })
    return cams


def pick_codec(width, height, fps):
    """探测并缓存一个可用的编码器，返回 (fourcc, 扩展名)。"""
    key = (width, height, round(fps, 2))
    if key in _CODEC_CACHE:
        return _CODEC_CACHE[key]
    result = ("mp4v", ".mp4")
    for fourcc, ext in CODECS:
        p = os.path.join(tempfile.gettempdir(), f"monitorcam_probe_{fourcc}{ext}")
        try:
            vw = cv2.VideoWriter(p, cv2.VideoWriter_fourcc(*fourcc), fps, (width, height))
            if vw.isOpened():
                vw.write(np.zeros((height, width, 3), dtype=np.uint8))
            vw.release()
            if os.path.exists(p) and os.path.getsize(p) > 0:
                result = (fourcc, ext)
                break
        except Exception:
            pass
        finally:
            try:
                if os.path.exists(p):
                    os.remove(p)
            except OSError:
                pass
    _CODEC_CACHE[key] = result
    return result


class Recorder(threading.Thread):
    """一路摄像头的录制线程。"""

    def __init__(self, camera_id, cfg, db, detector, stop_event,
                 on_frame=None, on_event=None, on_segment=None, on_error=None):
        super().__init__(daemon=True)
        self.camera_id = camera_id
        self.camera_name = tr("cam_name", i=camera_id)
        self.cfg = cfg
        self.db = db
        self.detector = detector
        self.stop_event = stop_event
        self.on_frame = on_frame
        self.on_event = on_event
        self.on_segment = on_segment
        self.on_error = on_error

        self.width = 640
        self.height = 480
        self.fps = 20.0
        self.fourcc = "mp4v"
        self.ext = ".mp4"
        self.writer = None
        self.seg_id = None
        self.segment_path = None
        self.segment_start_ts = 0.0
        self.frame_index = 0
        self.motion_now = False
        self.risk_scorer = RiskScorer(cfg) if cfg.get("risk_enabled") else None

    # ---------- 摄像头 ----------
    def _open_camera(self):
        cap = cv2.VideoCapture(self.camera_id, cv2.CAP_DSHOW)
        if not cap.isOpened():
            cap = cv2.VideoCapture(self.camera_id)
        if not cap.isOpened():
            return None
        res = RES_MAP.get(self.cfg.get("resolution"))
        if res:
            cap.set(cv2.CAP_PROP_FRAME_WIDTH, res[0])
            cap.set(cv2.CAP_PROP_FRAME_HEIGHT, res[1])
        ok, frame = cap.read()
        if not ok:
            cap.release()
            return None
        self.height, self.width = frame.shape[:2]
        return cap

    def _estimate_fps(self, cap, samples=12):
        t0 = time.time()
        n = 0
        for _ in range(samples):
            ok, _ = cap.read()
            if not ok:
                break
            n += 1
        dt = time.time() - t0
        if n and dt > 0:
            fps = n / dt
            return float(np.clip(fps, 5.0, 30.0))
        return 20.0

    # ---------- 分段 ----------
    def _new_segment(self):
        base = self.cfg.get("storage_dir")
        cam_dir = os.path.join(base, self.camera_name)
        os.makedirs(cam_dir, exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        self.fourcc, self.ext = pick_codec(self.width, self.height, self.fps)
        self.segment_path = os.path.join(cam_dir, f"{self.camera_name}_{stamp}{self.ext}")
        self.writer = cv2.VideoWriter(
            self.segment_path, cv2.VideoWriter_fourcc(*self.fourcc),
            self.fps, (self.width, self.height),
        )
        if not self.writer.isOpened():
            # 极少数情况回退
            self.fourcc, self.ext = "mp4v", ".mp4"
            self.segment_path = os.path.join(cam_dir, f"{self.camera_name}_{stamp}.mp4")
            self.writer = cv2.VideoWriter(
                self.segment_path, cv2.VideoWriter_fourcc(*self.fourcc),
                self.fps, (self.width, self.height),
            )
        self.segment_start_ts = time.time()
        self.frame_index = 0
        self.seg_id = self.db.add_segment(
            self.camera_id, self.camera_name, self.segment_path,
            self.segment_start_ts, self.fps,
        )

    def _finalize_segment(self):
        if self.writer is not None:
            try:
                self.writer.release()
            except Exception:
                pass
            self.writer = None
        if self.seg_id is not None and self.segment_path:
            try:
                size = os.path.getsize(self.segment_path) if os.path.exists(self.segment_path) else 0
            except OSError:
                size = 0
            self.db.finish_segment(self.seg_id, time.time(), size, self.frame_index)
            if self.on_segment:
                try:
                    self.on_segment(self.camera_id, {
                        "path": self.segment_path, "size": size,
                        "start_time": self.segment_start_ts,
                        "frames": self.frame_index,
                    })
                except Exception:
                    pass
        self.seg_id = None
        self.segment_path = None

    # ---------- 叠加 ----------
    @staticmethod
    def _draw_overlay(frame, camera_name, detections, motion_boxes, motion_now):
        ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        cv2.rectangle(frame, (0, 0), (frame.shape[1], 34), (0, 0, 0), -1)
        cv2.putText(frame, f"{camera_name}  {ts}", (10, 24),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 1, cv2.LINE_AA)
        if motion_now:
            cv2.putText(frame, "MOTION", (frame.shape[1] - 120, 24),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 255), 2, cv2.LINE_AA)
        for (x, y, w, h) in motion_boxes:
            cv2.rectangle(frame, (x, y), (x + w, y + h), (0, 255, 0), 1)
        for d in detections:
            x1, y1, x2, y2 = d["box"]
            color = (255, 0, 0) if d["label"] == "person" else (0, 140, 255)
            cv2.rectangle(frame, (x1, y1), (x2, y2), color, 2)
            label = f"{d['zh']} {d['conf']:.2f}"
            cv2.rectangle(frame, (x1, max(0, y1 - 18)), (x2, y1), color, -1)
            cv2.putText(frame, label, (x1 + 2, max(14, y1 - 4)),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.45, (0, 0, 0), 1, cv2.LINE_AA)

    # ---------- 事件 ----------
    def _emit_event(self, ts, kind, label, confidence, details):
        if self.on_event:
            try:
                self.on_event(self.camera_id, {
                    "ts": ts, "kind": kind, "label": label,
                    "confidence": confidence, "details": details,
                })
            except Exception:
                pass

    def _maybe_emit_risk(self, detections, now):
        """基于当前检测结果做可疑行为判定并落库。"""
        if self.risk_scorer is None or self.segment_path is None:
            return
        try:
            res = self.risk_scorer.evaluate(detections, self.width, self.height, now)
        except Exception:
            return
        if not res:
            return
        self.db.add_event(
            self.camera_id, self.camera_name, now, "risk", res["label"],
            res["confidence"], res["details"], self.segment_path, self.frame_index,
        )
        self.db.mark_segment_risk(self.segment_path)
        self._emit_event(now, "risk", res["label"], res["confidence"], res["details"])

    def run(self):
        cap = self._open_camera()
        if cap is None:
            self._emit_event(time.time(), "error", tr("cam_open_fail"), 0, {})
            if self.on_error:
                self.on_error(self.camera_id, tr("cam_open_fail"))
            return

        self.fps = self._estimate_fps(cap)
        motion = MotionDetector(self.cfg.get("motion_sensitivity"))
        motion_threshold = float(self.cfg.get("motion_min_score", 0.0015))
        self._new_segment()

        last_detect = 0.0
        last_motion_event = 0.0
        last_detect_event = 0.0
        last_preview = 0.0
        last_storage_check = 0.0
        consecutive_fail = 0

        detect_fps = float(self.cfg.get("detect_fps") or 2)
        detect_interval = 1.0 / max(0.1, detect_fps)
        segment_seconds = float(self.cfg.get("segment_minutes") or 5) * 60.0
        limit_bytes = float(self.cfg.get("storage_limit_mb") or 2048) * 1024 * 1024
        detect_enabled = bool(self.cfg.get("detection_enabled"))
        motion_enabled = bool(self.cfg.get("motion_enabled"))
        risk_enabled = bool(self.cfg.get("risk_enabled"))

        while not self.stop_event.is_set():
            ok, frame = cap.read()
            now = time.time()
            if not ok:
                consecutive_fail += 1
                if consecutive_fail > 10:
                    self._finalize_segment()
                    cap.release()
                    if self.on_error:
                        self.on_error(self.camera_id, tr("cam_lost"))
                    return
                time.sleep(2)
                continue
            consecutive_fail = 0

            detections = []
            motion_boxes = []
            self.motion_now = False

            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            if motion_enabled:
                score, motion_boxes = motion.process(gray)
                if motion_boxes and score >= motion_threshold:
                    self.motion_now = True
                    if now - last_motion_event >= float(self.cfg.get("motion_debounce", 5)):
                        last_motion_event = now
                        self.db.add_event(
                            self.camera_id, self.camera_name, now, "motion", tr("label_motion"),
                            0.0, {"boxes": len(motion_boxes), "score": round(score, 6)},
                            self.segment_path, self.frame_index,
                        )
                        self._emit_event(now, "motion", tr("label_motion"), 0.0,
                                         {"boxes": len(motion_boxes)})

            need_detect = detect_enabled or risk_enabled
            if need_detect and self.detector is not None and now - last_detect >= detect_interval:
                last_detect = now
                try:
                    detections = self.detector.detect(frame)
                except Exception:
                    detections = []
                if detect_enabled and detections:
                    counts = {}
                    top = None
                    top_conf = 0.0
                    for d in detections:
                        counts[d["label"]] = counts.get(d["label"], 0) + 1
                        if d["conf"] > top_conf:
                            top, top_conf = d["label"], d["conf"]
                    has_person = "person" in counts
                    label = tr("label_person") if has_person else tr("label_detected", name=class_zh(top))
                    if now - last_detect_event >= float(self.cfg.get("detect_debounce", 3)):
                        last_detect_event = now
                        self.db.add_event(
                            self.camera_id, self.camera_name, now, "detection",
                            label, top_conf,
                            {"counts": counts, "total": len(detections), "has_person": has_person},
                            self.segment_path, self.frame_index,
                        )
                        self._emit_event(now, "detection", label, top_conf, {"counts": counts})

                if risk_enabled:
                    self._maybe_emit_risk(detections, now)

            self._draw_overlay(frame, self.camera_name, detections, motion_boxes, self.motion_now)
            if self.writer is not None:
                try:
                    self.writer.write(frame)
                except Exception:
                    pass
            self.frame_index += 1

            # 预览（节流到约 5 fps）
            if self.on_frame and now - last_preview >= 0.2:
                last_preview = now
                try:
                    self.on_frame(self.camera_id, frame.copy())
                except Exception:
                    pass

            # 分段轮转
            if now - self.segment_start_ts >= segment_seconds:
                self._finalize_segment()
                self._new_segment()

            # 存储上限检查
            if now - last_storage_check >= 30:
                last_storage_check = now
                try:
                    deleted = storage.enforce_limit(
                        self.cfg.get("storage_dir"), limit_bytes, self.db)
                    if deleted and self.on_event:
                        self.on_event(self.camera_id, {
                            "ts": now, "kind": "storage", "label": tr("storage_event", n=len(deleted)),
                            "confidence": 0, "details": {},
                        })
                except Exception:
                    pass

        self._finalize_segment()
        cap.release()


class Previewer(threading.Thread):
    """一路摄像头的实时预览线程：只取画面，不录制、不检测、不写盘。"""

    def __init__(self, camera_id, cfg, stop_event, on_frame=None, on_error=None):
        super().__init__(daemon=True)
        self.camera_id = camera_id
        self.camera_name = tr("cam_name", i=camera_id)
        self.cfg = cfg
        self.stop_event = stop_event
        self.on_frame = on_frame
        self.on_error = on_error

    def _open_camera(self):
        cap = cv2.VideoCapture(self.camera_id, cv2.CAP_DSHOW)
        if not cap.isOpened():
            cap = cv2.VideoCapture(self.camera_id)
        if not cap.isOpened():
            return None
        res = RES_MAP.get(self.cfg.get("resolution"))
        if res:
            cap.set(cv2.CAP_PROP_FRAME_WIDTH, res[0])
            cap.set(cv2.CAP_PROP_FRAME_HEIGHT, res[1])
        ok, frame = cap.read()
        if not ok:
            cap.release()
            return None
        return cap

    def _draw_overlay(self, frame):
        ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        cv2.rectangle(frame, (0, 0), (frame.shape[1], 34), (0, 0, 0), -1)
        cv2.putText(frame, f"{self.camera_name}  {ts}  {tr('preview_overlay')}", (10, 24),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 1, cv2.LINE_AA)

    def _emit_error(self, msg):
        if self.on_error:
            try:
                self.on_error(self.camera_id, msg)
            except Exception:
                pass

    def run(self):
        cap = self._open_camera()
        if cap is None:
            self._emit_error(tr("cam_open_fail"))
            return
        last_frame = 0.0
        fails = 0
        while not self.stop_event.is_set():
            ok, frame = cap.read()
            now = time.time()
            if not ok:
                fails += 1
                if fails > 10:
                    self._emit_error(tr("cam_lost"))
                    break
                time.sleep(2)
                continue
            fails = 0
            self._draw_overlay(frame)
            if self.on_frame and now - last_frame >= 0.2:
                last_frame = now
                try:
                    self.on_frame(self.camera_id, frame.copy())
                except Exception:
                    pass
        cap.release()

