"""线程安全的“最新帧”缓存，供局域网后台实时画面使用。"""
import threading

import cv2


class FrameHub:
    def __init__(self):
        self._lock = threading.Lock()
        self._jpeg = {}
        self._enabled = False

    def set_enabled(self, enabled):
        with self._lock:
            self._enabled = bool(enabled)
            if not enabled:
                self._jpeg.clear()

    @property
    def enabled(self):
        with self._lock:
            return self._enabled

    def put(self, camera_id, frame_bgr):
        """把一帧 BGR 图像编码成 JPEG 缓存起来；未启用时不做任何事。"""
        if not self._enabled:
            return
        try:
            ok, buf = cv2.imencode(
                ".jpg", frame_bgr,
                [int(cv2.IMWRITE_JPEG_QUALITY), 62],
            )
        except Exception:
            return
        if not ok:
            return
        data = buf.tobytes()
        with self._lock:
            self._jpeg[int(camera_id)] = data

    def get(self, camera_id):
        """返回某摄像头的最新 JPEG 字节，没有则返回 None。"""
        with self._lock:
            return self._jpeg.get(int(camera_id))
