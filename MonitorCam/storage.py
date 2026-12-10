"""存储空间管理：统计总大小、超限自动删除最老分段。"""
import os

VIDEO_EXTS = {".mp4", ".avi", ".mkv", ".mov"}


def total_video_size(directory):
    total = 0
    if not os.path.isdir(directory):
        return 0
    for root, _dirs, files in os.walk(directory):
        for f in files:
            if os.path.splitext(f)[1].lower() in VIDEO_EXTS:
                try:
                    total += os.path.getsize(os.path.join(root, f))
                except OSError:
                    pass
    return total


def _oldest_file(directory):
    best = None
    best_mtime = None
    for root, _dirs, files in os.walk(directory):
        for f in files:
            if os.path.splitext(f)[1].lower() in VIDEO_EXTS:
                p = os.path.join(root, f)
                try:
                    m = os.path.getmtime(p)
                except OSError:
                    continue
                if best_mtime is None or m < best_mtime:
                    best, best_mtime = p, m
    return best


def enforce_limit(directory, limit_bytes, db):
    """超限后反复删除最老的分段，直到回到上限以内。返回删除的路径列表。"""
    deleted = []
    for _ in range(1000):
        total = total_video_size(directory)
        if total <= limit_bytes:
            break
        segs = db.all_segments_for_storage()
        target = None
        if segs:
            target = segs[0]["path"]
        else:
            target = _oldest_file(directory)
        if not target:
            break
        if os.path.exists(target):
            try:
                os.remove(target)
                deleted.append(target)
            except OSError:
                break
        else:
            db.delete_segment_by_path(target)
            continue
        db.delete_segment_by_path(target)
    return deleted
