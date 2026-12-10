"""局域网后台 HTTP 服务：控制录制、实时画面、录像回放与事件标记。"""
import json
import os
import re
import secrets
import shutil
import socket
import threading
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs

from . import storage
from .summary import summarize
from .webui import PAGE, LOGIN_PAGE
from .i18n import tr


def get_lan_ip():
    """尽力返回本机在局域网中的 IPv4 地址。"""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("8.8.8.8", 80))
        return s.getsockname()[0]
    except Exception:
        pass
    finally:
        s.close()
    try:
        return socket.gethostbyname(socket.gethostname())
    except Exception:
        return "127.0.0.1"


def _fmt_size(n):
    if n >= 1024 * 1024:
        return f"{n / 1024 / 1024:.1f} MB"
    if n >= 1024:
        return f"{n / 1024:.0f} KB"
    return f"{n} B"


class _Server(ThreadingHTTPServer):
    allow_reuse_address = True
    daemon_threads = True


class WebBackend:
    """在后台线程运行 HTTP 服务；通过 Qt 信号桥接 GUI 操作。"""

    def __init__(self, cfg, db, frame_hub, bridge, status_cb):
        self.cfg = cfg
        self.db = db
        self.frame_hub = frame_hub
        self.bridge = bridge
        self.status_cb = status_cb
        self.server = None
        self.thread = None
        self.port = 0
        self.running = False
        self.error = None
        self.password = ""
        self.token = None

    @property
    def lan_ip(self):
        return get_lan_ip()

    def start(self):
        if self.running:
            return True
        port = int(self.cfg.get("web_port") or 8000)
        self.password = str(self.cfg.get("web_password") or "")
        self.token = secrets.token_hex(16) if self.password else None
        handler = self._make_handler()
        try:
            self.server = _Server(("0.0.0.0", port), handler)
        except Exception as e:
            self.error = str(e)
            self.server = None
            self.running = False
            return False
        self.port = port
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.running = True
        self.frame_hub.set_enabled(True)
        return True

    def stop(self):
        self.frame_hub.set_enabled(False)
        if self.server is not None:
            try:
                self.server.shutdown()
                self.server.server_close()
            except Exception:
                pass
            self.server = None
        self.running = False

    # ---------- 路由 ----------
    def _make_handler(self):
        backend = self

        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"
            server_version = "MonitorCam/1.0"

            def log_message(self, *args):
                pass

            def _send_json(self, obj, status=200):
                data = json.dumps(obj, ensure_ascii=False).encode("utf-8")
                self.send_response(status)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Content-Length", str(len(data)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(data)

            def _send_bytes(self, data, ctype, status=200, extra=None):
                self.send_response(status)
                self.send_header("Content-Type", ctype)
                self.send_header("Content-Length", str(len(data)))
                self.send_header("Cache-Control", "no-store")
                for k, v in (extra or {}).items():
                    self.send_header(k, v)
                self.end_headers()
                self.wfile.write(data)

            def _read_json(self):
                try:
                    n = int(self.headers.get("Content-Length") or 0)
                    if n <= 0 or n > 1_000_000:
                        return {}
                    return json.loads(self.rfile.read(n).decode("utf-8"))
                except Exception:
                    return {}

            def _cookie(self, name):
                raw = self.headers.get("Cookie")
                if not raw:
                    return None
                for part in raw.split(";"):
                    if "=" in part:
                        k, v = part.strip().split("=", 1)
                        if k == name:
                            return v
                return None

            def _authed(self):
                if not backend.password:
                    return True
                return self._cookie("mc_token") == backend.token

            def _send_auth_required(self):
                self._send_json({"error": "unauthorized"}, 401)

            def _seg_dict(self, s):
                duration = 0.0
                if s["end_time"] and s["start_time"]:
                    duration = max(0.0, s["end_time"] - s["start_time"])
                start = datetime.fromtimestamp(s["start_time"]).strftime("%Y-%m-%d %H:%M:%S")
                return {
                    "id": s["id"], "camera_id": s["camera_id"],
                    "camera_name": s["camera_name"], "start": start,
                    "start_time": s["start_time"], "duration": round(duration, 1),
                    "size": s["size"], "size_text": _fmt_size(s["size"]),
                    "fps": s["fps"], "frames": s["frames"],
                    "has_risk": bool(s.get("has_risk", False)),
                }

            def _events_for(self, seg_id):
                try:
                    seg = backend.db.segment_by_id(int(seg_id))
                except Exception:
                    seg = None
                if not seg:
                    return {"fps": 20.0, "frames": 0, "events": []}
                fps = seg["fps"] or 20.0
                if fps <= 0:
                    fps = 20.0
                events = backend.db.events_for_segment(seg["path"])
                out = []
                for e in events:
                    if e["kind"] == "motion":
                        type_key, type_zh = "motion", tr("kind_motion")
                    elif e["kind"] == "risk":
                        type_key, type_zh = "risk", tr("kind_risk")
                    else:
                        type_key, type_zh = "detection", tr("kind_detection")
                    out.append({
                        "ts": e["ts"],
                        "time": datetime.fromtimestamp(e["ts"]).strftime("%H:%M:%S"),
                        "kind": e["kind"],
                        "type": type_key,
                        "type_zh": type_zh,
                        "label": e["label"],
                        "confidence": e["confidence"],
                        "frame_index": e["frame_index"],
                        "seconds": e["frame_index"] / fps,
                    })
                return {"fps": fps, "frames": seg["frames"], "events": out}

            def _serve_video(self, seg_id):
                try:
                    seg = backend.db.segment_by_id(int(seg_id))
                except Exception:
                    seg = None
                if not seg:
                    self._send_json({"error": "segment not found"}, 404)
                    return
                path = seg["path"]
                if not os.path.exists(path):
                    self._send_json({"error": "file missing"}, 404)
                    return
                size = os.path.getsize(path)
                ctype = "video/mp4" if path.lower().endswith(".mp4") else "video/x-msvideo"
                rng = self.headers.get("Range")

                if not rng:
                    self.send_response(200)
                    self.send_header("Content-Type", ctype)
                    self.send_header("Content-Length", str(size))
                    self.send_header("Accept-Ranges", "bytes")
                    self.end_headers()
                    with open(path, "rb") as f:
                        shutil.copyfileobj(f, self.wfile, 65536)
                    return

                m = re.fullmatch(r"bytes=(\d*)-(\d*)", rng.strip())
                if not m:
                    self.send_response(416)
                    self.send_header("Content-Range", f"bytes */{size}")
                    self.end_headers()
                    return
                s, e = m.group(1), m.group(2)
                if s == "" and e == "":
                    self.send_response(416)
                    self.send_header("Content-Range", f"bytes */{size}")
                    self.end_headers()
                    return
                if s == "":
                    suffix = int(e)
                    start = max(0, size - suffix)
                    end = size - 1
                else:
                    start = int(s)
                    end = int(e) if e != "" else size - 1
                if start >= size or start > end:
                    self.send_response(416)
                    self.send_header("Content-Range", f"bytes */{size}")
                    self.end_headers()
                    return
                end = min(end, size - 1)
                length = end - start + 1
                self.send_response(206)
                self.send_header("Content-Type", ctype)
                self.send_header("Content-Length", str(length))
                self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
                self.send_header("Accept-Ranges", "bytes")
                self.end_headers()
                with open(path, "rb") as f:
                    f.seek(start)
                    remaining = length
                    while remaining > 0:
                        chunk = f.read(min(65536, remaining))
                        if not chunk:
                            break
                        self.wfile.write(chunk)
                        remaining -= len(chunk)

            def do_GET(self):
                parsed = urlparse(self.path)
                path = parsed.path
                qs = parse_qs(parsed.query)

                if path == "/":
                    if self._authed():
                        self._send_bytes(PAGE.encode("utf-8"), "text/html; charset=utf-8")
                    else:
                        self._send_bytes(LOGIN_PAGE.encode("utf-8"), "text/html; charset=utf-8")
                    return
                if not self._authed():
                    self._send_auth_required()
                    return

                if path == "/api/status":
                    self._send_json(backend.status_cb())
                elif path == "/api/segments":
                    segs = backend.db.segments(order_desc=True, limit=500)
                    self._send_json([self._seg_dict(s) for s in segs])
                elif path == "/api/events":
                    self._send_json(self._events_for(qs.get("segment", [None])[0]))
                elif path == "/api/summary":
                    span = qs.get("span", ["hour"])[0]
                    if span not in ("hour", "day"):
                        span = "hour"
                    self._send_json({"text": summarize(backend.db, span=span)})
                elif path.startswith("/api/frame/"):
                    cid = path.rsplit("/", 1)[-1]
                    data = backend.frame_hub.get(cid)
                    if data:
                        self._send_bytes(data, "image/jpeg")
                    else:
                        self._send_json({"error": "no frame"}, 404)
                elif path.startswith("/video/"):
                    self._serve_video(path.rsplit("/", 1)[-1])
                else:
                    self._send_json({"error": "not found"}, 404)

            def do_POST(self):
                parsed = urlparse(self.path)
                path = parsed.path
                body = self._read_json()

                if path == "/api/login":
                    if backend.password and body.get("password") == backend.password:
                        data = json.dumps({"ok": True}).encode("utf-8")
                        self.send_response(200)
                        self.send_header("Content-Type", "application/json; charset=utf-8")
                        self.send_header("Content-Length", str(len(data)))
                        self.send_header("Cache-Control", "no-store")
                        self.send_header("Set-Cookie",
                                         f"mc_token={backend.token}; Path=/; HttpOnly; SameSite=Lax")
                        self.end_headers()
                        self.wfile.write(data)
                    else:
                        self._send_json({"ok": False, "error": "wrong password"}, 401)
                    return

                if not self._authed():
                    self._send_auth_required()
                    return

                if path == "/api/start":
                    ids = body.get("cameras") or []
                    backend.bridge.start_requested.emit([int(i) for i in ids])
                    self._send_json({"ok": True})
                elif path == "/api/stop":
                    backend.bridge.stop_requested.emit()
                    self._send_json({"ok": True})
                elif path == "/api/preview":
                    ids = body.get("cameras") or []
                    backend.bridge.preview_requested.emit([int(i) for i in ids])
                    self._send_json({"ok": True})
                elif path == "/api/preview_stop":
                    backend.bridge.preview_stop_requested.emit()
                    self._send_json({"ok": True})
                elif path == "/api/select":
                    ids = body.get("cameras") or []
                    backend.bridge.select_requested.emit([int(i) for i in ids])
                    self._send_json({"ok": True})
                elif path == "/api/refresh":
                    backend.bridge.refresh_requested.emit()
                    self._send_json({"ok": True})
                elif path == "/api/delete":
                    self._do_delete(body.get("id"))
                else:
                    self._send_json({"error": "not found"}, 404)

            def _do_delete(self, seg_id):
                try:
                    seg = backend.db.segment_by_id(int(seg_id))
                except Exception:
                    seg = None
                if not seg:
                    self._send_json({"ok": False, "error": "not found"}, 404)
                    return
                path = seg["path"]
                try:
                    if os.path.exists(path):
                        os.remove(path)
                except Exception as e:
                    self._send_json({"ok": False, "error": str(e)}, 500)
                    return
                backend.db.delete_segment_by_path(path)
                self._send_json({"ok": True})

        return Handler
