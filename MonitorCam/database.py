"""SQLite 数据库：录像分段与事件记录。"""
import json
import os
import sqlite3
import threading

from . import config


class DB:
    def __init__(self):
        self.path = os.path.join(config.app_data_dir(), "monitor.db")
        self._lock = threading.Lock()
        self.conn = sqlite3.connect(self.path, check_same_thread=False)
        self.conn.execute("PRAGMA journal_mode=WAL")
        self._init()

    def _init(self):
        c = self.conn
        c.execute(
            """CREATE TABLE IF NOT EXISTS segments(
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                camera_id INTEGER,
                camera_name TEXT,
                path TEXT,
                start_time REAL,
                end_time REAL,
                size INTEGER,
                fps REAL,
                frames INTEGER
            )"""
        )
        c.execute(
            """CREATE TABLE IF NOT EXISTS events(
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                camera_id INTEGER,
                camera_name TEXT,
                ts REAL,
                kind TEXT,
                label TEXT,
                confidence REAL,
                details TEXT,
                segment_path TEXT,
                frame_index INTEGER
            )"""
        )
        c.execute("CREATE INDEX IF NOT EXISTS idx_events_ts ON events(ts)")
        c.execute("CREATE INDEX IF NOT EXISTS idx_segments_start ON segments(start_time)")
        try:
            c.execute("ALTER TABLE segments ADD COLUMN has_risk INTEGER DEFAULT 0")
        except sqlite3.OperationalError:
            pass
        self.conn.commit()

    def add_segment(self, camera_id, camera_name, path, start_time, fps):
        with self._lock:
            cur = self.conn.execute(
                "INSERT INTO segments(camera_id, camera_name, path, start_time, end_time, size, fps, frames) "
                "VALUES(?,?,?,?,0,0,?,0)",
                (camera_id, camera_name, path, start_time, fps),
            )
            self.conn.commit()
            return cur.lastrowid

    def finish_segment(self, seg_id, end_time, size, frames):
        with self._lock:
            self.conn.execute(
                "UPDATE segments SET end_time=?, size=?, frames=? WHERE id=?",
                (end_time, size, frames, seg_id),
            )
            self.conn.commit()

    def add_event(self, camera_id, camera_name, ts, kind, label, confidence,
                  details, segment_path, frame_index):
        with self._lock:
            self.conn.execute(
                "INSERT INTO events(camera_id, camera_name, ts, kind, label, confidence, details, segment_path, frame_index) "
                "VALUES(?,?,?,?,?,?,?,?,?)",
                (camera_id, camera_name, ts, kind, label, confidence,
                 json.dumps(details, ensure_ascii=False), segment_path, frame_index),
            )
            self.conn.commit()

    def mark_segment_risk(self, path):
        with self._lock:
            self.conn.execute(
                "UPDATE segments SET has_risk=1 WHERE path=?", (path,))
            self.conn.commit()

    def segments(self, camera_id=None, order_desc=True, limit=None):
        sql = ("SELECT id, camera_id, camera_name, path, start_time, end_time, size, "
               "fps, frames, has_risk FROM segments")
        args = []
        if camera_id is not None:
            sql += " WHERE camera_id=?"
            args.append(camera_id)
        sql += " ORDER BY start_time " + ("DESC" if order_desc else "ASC")
        if limit:
            sql += " LIMIT ?"
            args.append(limit)
        with self._lock:
            rows = self.conn.execute(sql, args).fetchall()
        return [
            {
                "id": r[0], "camera_id": r[1], "camera_name": r[2], "path": r[3],
                "start_time": r[4], "end_time": r[5], "size": r[6], "fps": r[7],
                "frames": r[8], "has_risk": bool(r[9]),
            }
            for r in rows
        ]

    def segment_by_id(self, seg_id):
        with self._lock:
            r = self.conn.execute(
                "SELECT id, camera_id, camera_name, path, start_time, end_time, size, "
                "fps, frames, has_risk FROM segments WHERE id=?",
                (seg_id,),
            ).fetchone()
        if not r:
            return None
        return {
            "id": r[0], "camera_id": r[1], "camera_name": r[2], "path": r[3],
            "start_time": r[4], "end_time": r[5], "size": r[6], "fps": r[7],
            "frames": r[8], "has_risk": bool(r[9]),
        }

    def events_for_segment(self, segment_path):
        with self._lock:
            rows = self.conn.execute(
                "SELECT ts, kind, label, confidence, details, frame_index FROM events "
                "WHERE segment_path=? ORDER BY frame_index ASC",
                (segment_path,),
            ).fetchall()
        return [
            {
                "ts": r[0], "kind": r[1], "label": r[2], "confidence": r[3],
                "details": json.loads(r[4]) if r[4] else {}, "frame_index": r[5],
            }
            for r in rows
        ]

    def events_range(self, start, end, camera_id=None):
        sql = "SELECT camera_id, camera_name, ts, kind, label, confidence, details FROM events WHERE ts>=? AND ts<?"
        args = [start, end]
        if camera_id is not None:
            sql += " AND camera_id=?"
            args.append(camera_id)
        sql += " ORDER BY ts ASC"
        with self._lock:
            rows = self.conn.execute(sql, args).fetchall()
        return [
            {
                "camera_id": r[0], "camera_name": r[1], "ts": r[2], "kind": r[3],
                "label": r[4], "confidence": r[5],
                "details": json.loads(r[6]) if r[6] else {},
            }
            for r in rows
        ]

    def delete_segment_by_path(self, path):
        with self._lock:
            self.conn.execute("DELETE FROM segments WHERE path=?", (path,))
            self.conn.commit()

    def all_segments_for_storage(self):
        with self._lock:
            rows = self.conn.execute(
                "SELECT path, start_time, size FROM segments ORDER BY start_time ASC"
            ).fetchall()
        return [{"path": r[0], "start_time": r[1], "size": r[2]} for r in rows]
