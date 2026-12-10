"""基于检测事件的分时段内容总结（本地生成自然语言摘要）。"""
import time
from collections import defaultdict
from datetime import datetime

from .detector import class_zh
from .i18n import tr


def _bucket_key(ts, span):
    dt = datetime.fromtimestamp(ts)
    if span == "day":
        return dt.strftime("%Y-%m-%d")
    return dt.strftime("%Y-%m-%d %H:00")


def _bucket_label(ts, span):
    dt = datetime.fromtimestamp(ts)
    if span == "day":
        return dt.strftime("%Y-%m-%d")
    return dt.strftime("%m-%d %H:00")


def summarize(db, span="hour", recent_hours=24):
    now = time.time()
    if span == "day":
        start = now - 7 * 86400
        unit = tr("summary_unit_day")
        title_span = tr("summary_recent7")
    else:
        start = now - recent_hours * 3600
        unit = tr("summary_unit_hour")
        title_span = tr("summary_recent24")

    events = db.events_range(start, now)

    # 按 (摄像头, 时段) 聚合
    buckets = defaultdict(lambda: {
        "motion": 0, "detect": 0, "person": 0, "risk": 0,
        "counts": defaultdict(int),
        "first_ts": None, "last_ts": None,
    })
    per_cam = defaultdict(lambda: {
        "motion": 0, "detect": 0, "person": 0, "risk": 0, "counts": defaultdict(int),
    })

    for e in events:
        key = (e["camera_name"], _bucket_key(e["ts"], span))
        b = buckets[key]
        c = per_cam[e["camera_name"]]
        if b["first_ts"] is None or e["ts"] < b["first_ts"]:
            b["first_ts"] = e["ts"]
        if b["last_ts"] is None or e["ts"] > b["last_ts"]:
            b["last_ts"] = e["ts"]
        if e["kind"] == "motion":
            b["motion"] += 1
            c["motion"] += 1
        elif e["kind"] == "detection":
            b["detect"] += 1
            c["detect"] += 1
            if e["details"].get("has_person"):
                b["person"] += 1
                c["person"] += 1
            for cls, n in (e["details"].get("counts") or {}).items():
                b["counts"][cls] += n
                c["counts"][cls] += n
        elif e["kind"] == "risk":
            b["risk"] += 1
            c["risk"] += 1

    lines = []
    lines.append(tr("summary_generated", t=datetime.now().strftime("%Y-%m-%d %H:%M:%S")))
    lines.append(tr("summary_range", span=title_span, unit=unit))
    lines.append("")

    # 按时间排序的时段条目
    def sort_key(item):
        cam, bucket = item[0]
        first = item[1]["first_ts"] or 0
        return (bucket, cam, first)

    active = [(k, v) for k, v in buckets.items()]
    active.sort(key=sort_key)

    if not active:
        lines.append(tr("summary_none"))
    else:
        lines.append(tr("summary_each_title"))
        for (cam, bucket), b in active:
            parts = []
            if b["risk"]:
                parts.append(tr("summary_risk_part", n=b["risk"]))
            if b["motion"]:
                parts.append(tr("summary_motion_part", n=b["motion"]))
            if b["person"]:
                parts.append(tr("summary_person_part", n=b["person"]))
            elif b["detect"]:
                parts.append(tr("summary_detect_part", n=b["detect"]))
            obj = "、".join(f"{class_zh(k)}×{v}" for k, v in
                            sorted(b["counts"].items(), key=lambda x: -x[1])[:6])
            if obj:
                parts.append(tr("summary_obj_part", obj=obj))
            lines.append(f"- {bucket}｜{cam}：{'，'.join(parts)}")

    lines.append("")
    lines.append(tr("summary_total_title"))
    if not per_cam:
        lines.append(tr("summary_none2"))
    for cam in sorted(per_cam):
        c = per_cam[cam]
        obj = "、".join(f"{class_zh(k)}×{v}" for k, v in
                        sorted(c["counts"].items(), key=lambda x: -x[1])[:8])
        lines.append(
            tr("summary_cam_line", cam=cam, risk=c["risk"], motion=c["motion"],
               person=c["person"], detect=c["detect"]) + (f"；{obj}" if obj else "")
        )

    return "\n".join(lines)
