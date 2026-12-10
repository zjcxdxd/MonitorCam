"""基于 YOLO 检测结果的可疑行为规则判定（纯本地，无需额外模型）。

针对“监控时本人通常不在场”的场景，对画面中的人员做行为判定：
  - 疑似伸手触物：人员框与桌面/贵重物品框接近或重叠；
  - 疑似贴近注视：人员占据画面比例很大（贴近摄像头/书桌）；
  - 长时间停留：人员持续出现在画面中超过设定时长（如静止注视）。
普通路过（人员不靠近物品、不贴近、停留时间短）不判为风险。
"""
VALUABLE_CLASSES = {
    "laptop", "mouse", "keyboard", "cell phone", "book", "bottle", "cup",
    "bowl", "knife", "scissors", "vase", "clock", "remote", "teddy bear",
    "suitcase", "handbag", "backpack", "tv", "potted plant",
}

from .i18n import tr


def _area(box):
    x1, y1, x2, y2 = box
    return max(0, x2 - x1) * max(0, y2 - y1)


def _boxes_near(a, b, fw, fh):
    """两个框是否重叠或距离很近（以画面尺寸为参考）。"""
    ax1, ay1, ax2, ay2 = a
    bx1, by1, bx2, by2 = b
    ox = max(0, min(ax2, bx2) - max(ax1, bx1))
    oy = max(0, min(ay2, by2) - max(ay1, by1))
    if ox > 0 and oy > 0:
        return True
    gx = 0 if ox > 0 else max(0, max(ax1, bx1) - min(ax2, bx2))
    gy = 0 if oy > 0 else max(0, max(ay1, by1) - min(ay2, by2))
    gap = max(gx, gy)
    return gap <= 0.12 * max(fw, fh)


class RiskScorer:
    """跟踪人员出现时长并判定风险，线程内使用（每个 Recorder 一个实例）。"""

    def __init__(self, cfg):
        self.cfg = cfg
        self._person_since = None
        self._last_emit = {}

    def reset(self):
        self._person_since = None
        self._last_emit = {}

    def evaluate(self, detections, frame_w, frame_h, now):
        if frame_w <= 0 or frame_h <= 0:
            return None
        persons = [d for d in detections if d.get("label") == "person"]
        if not persons:
            self._person_since = None
            return None

        person = max(persons, key=lambda d: _area(d["box"]))
        x1, y1, x2, y2 = person["box"]
        w = max(1, x2 - x1)
        h = max(1, y2 - y1)
        area_ratio = (w * h) / (frame_w * frame_h)
        height_ratio = h / frame_h

        objects = [d for d in detections if d.get("label") in VALUABLE_CLASSES]
        near_objects = any(_boxes_near(person["box"], o["box"], frame_w, frame_h)
                           for o in objects)

        if self._person_since is None:
            self._person_since = now
        dwell = max(0.0, now - self._person_since)

        close = height_ratio >= 0.60 or area_ratio >= 0.25
        linger = float(self.cfg.get("risk_linger_seconds") or 15)

        if near_objects:
            label = tr("risk_reach")
        elif close:
            label = tr("risk_close")
        elif dwell >= linger:
            label = tr("risk_linger")
        else:
            return None

        # 同标签事件节流，避免持续刷屏
        debounce = 20.0 if label == tr("risk_linger") else 10.0
        if now - self._last_emit.get(label, 0.0) < debounce:
            return None
        self._last_emit[label] = now

        return {
            "label": label,
            "confidence": round(float(person.get("conf", 0.0)), 3),
            "details": {
                "persons": len(persons),
                "area_ratio": round(area_ratio, 4),
                "height_ratio": round(height_ratio, 4),
                "near_objects": bool(near_objects),
                "objects": [o["label"] for o in objects][:8],
                "dwell_seconds": round(dwell, 1),
            },
        }
