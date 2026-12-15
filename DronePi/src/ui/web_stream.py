"""Web Server MJPEG siêu nhẹ (stdlib) kèm nút điều khiển Start/Reset/Failsafe/YOLO từ trình duyệt."""

from __future__ import annotations

import json
import queue
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Optional

import cv2
import numpy as np

from src.config_loader import WebStreamConfig

_INDEX_HTML = """<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>DronePi Live Monitor</title>
  <style>
    body { margin: 0; font-family: system-ui, sans-serif; background: #0f172a; color: #e2e8f0; }
    header { padding: 12px 20px; background: #1e293b; display: flex; justify-content: space-between; align-items: center; gap: 12px; }
    main { display: grid; grid-template-columns: minmax(320px, 1fr) 340px; gap: 16px; padding: 16px; max-width: 1240px; margin: 0 auto; }
    @media (max-width: 860px) { main { grid-template-columns: 1fr; } }
    .card { background: #1e293b; border-radius: 10px; padding: 14px; box-shadow: 0 2px 10px rgba(0,0,0,0.3); }
    img { width: 100%; border-radius: 8px; display: block; background: #000; }
    pre { font-size: 12.5px; white-space: pre-wrap; margin: 0; color: #93c5fd; }
    .badge { padding: 4px 12px; border-radius: 999px; background: #0284c7; font-size: 12px; font-weight: 700; }
    .controls { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; margin-bottom: 14px; }
    button { border: 0; border-radius: 8px; padding: 10px 12px; font-weight: 700; font-size: 13px; cursor: pointer; color: #fff; transition: opacity 0.15s; }
    button:hover { opacity: 0.9; }
    button:active { opacity: 0.75; }
    .btn-start { background: #16a34a; }
    .btn-reset { background: #475569; }
    .btn-stop { background: #dc2626; grid-column: span 2; font-size: 14px; padding: 12px; }
    .btn-yolo { background: #2563eb; grid-column: span 2; }
    .toast { font-size: 12px; color: #fbbf24; min-height: 18px; margin-bottom: 8px; }
  </style>
</head>
<body>
  <header>
    <strong>DronePi — Live Vision &amp; Navigation Monitor</strong>
    <span class="badge" id="stateBadge">CONNECTING</span>
  </header>
  <main>
    <div class="card">
      <img src="/stream.mjpg" alt="DronePi Camera Stream" />
    </div>
    <div class="card">
      <h3 style="margin:0 0 10px 0">Điều khiển từ xa (Web)</h3>
      <div class="controls">
        <button class="btn-start" onclick="sendCmd('start')">▶ Start Mission</button>
        <button class="btn-reset" onclick="sendCmd('reset')">↺ Reset (IDLE)</button>
        <button class="btn-yolo" id="yoloBtn" onclick="sendCmd('toggle_yolo')">AI YOLO: ...</button>
        <button class="btn-stop" onclick="sendCmd('failsafe')">■ FAILSAFE / E-STOP</button>
      </div>
      <div class="toast" id="toast"></div>
      <h3 style="margin:6px 0 8px 0">Telemetry / Trạng thái</h3>
      <pre id="statusBox">Đang chờ dữ liệu...</pre>
    </div>
  </main>
  <script>
    async function sendCmd(action) {
      const toast = document.getElementById('toast');
      try {
        const res = await fetch('/api/command', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ action })
        });
        const data = await res.json();
        toast.textContent = data.message || ('Đã gửi lệnh: ' + action);
        pollStatus();
      } catch (e) {
        toast.textContent = 'Lỗi gửi lệnh tới DronePi';
      }
    }

    async function pollStatus() {
      try {
        const res = await fetch('/status');
        const data = await res.json();
        document.getElementById('stateBadge').textContent = data.state || 'RUNNING';
        const yoloBtn = document.getElementById('yoloBtn');
        if (typeof data.yolo_enabled === 'boolean') {
          yoloBtn.textContent = data.yolo_enabled ? 'AI YOLO: ĐANG BẬT (Bấm để tắt)' : 'AI YOLO: ĐANG TẮT (Bấm để bật)';
          yoloBtn.style.background = data.yolo_enabled ? '#2563eb' : '#64748b';
        }
        document.getElementById('statusBox').textContent = JSON.stringify(data, null, 2);
      } catch (e) {
        document.getElementById('stateBadge').textContent = 'OFFLINE';
      }
    }
    setInterval(pollStatus, 400);
    pollStatus();
  </script>
</body>
</html>
"""

_ALLOWED_ACTIONS = {"start", "reset", "failsafe", "toggle_yolo"}


class WebStreamServer:
    """Phát luồng MJPEG tại /stream.mjpg, JSON tại /status, và nhận lệnh POST /api/command."""

    def __init__(self, config: WebStreamConfig) -> None:
        self._cfg = config
        self._lock = threading.Lock()
        self._latest_jpeg: Optional[bytes] = None
        self._latest_status: dict[str, Any] = {"state": "STARTING"}
        self._cmd_queue: "queue.Queue[str]" = queue.Queue()
        self._server: Optional[ThreadingHTTPServer] = None
        self._thread: Optional[threading.Thread] = None

    def pop_command(self) -> Optional[str]:
        """Lấy 1 lệnh người dùng bấm từ trình duyệt (non-blocking)."""
        try:
            return self._cmd_queue.get_nowait()
        except queue.Empty:
            return None

    def start(self) -> None:
        if not self._cfg.enabled:
            return

        parent = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, format: str, *args: Any) -> None:
                return

            def _send_json(self, code: int, payload: dict[str, Any]) -> None:
                body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
                self.send_response(code)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Cache-Control", "no-store")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def do_POST(self) -> None:
                if self.path != "/api/command":
                    self.send_error(404)
                    return
                try:
                    length = int(self.headers.get("Content-Length", "0"))
                    raw = self.rfile.read(min(length, 4096))
                    body = json.loads(raw.decode("utf-8") or "{}")
                    action = str(body.get("action", "")).strip().lower()
                except (ValueError, json.JSONDecodeError):
                    self._send_json(400, {"ok": False, "message": "JSON không hợp lệ"})
                    return

                if action not in _ALLOWED_ACTIONS:
                    self._send_json(400, {"ok": False, "message": f"Lệnh không hỗ trợ: {action}"})
                    return

                parent._cmd_queue.put(action)
                self._send_json(200, {"ok": True, "action": action, "message": f"Đã nhận lệnh: {action.upper()}"})

            def do_GET(self) -> None:
                if self.path in ("/", "/index.html"):
                    body = _INDEX_HTML.encode("utf-8")
                    self.send_response(200)
                    self.send_header("Content-Type", "text/html; charset=utf-8")
                    self.send_header("Content-Length", str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)
                elif self.path == "/status":
                    with parent._lock:
                        status_copy = dict(parent._latest_status)
                    self._send_json(200, status_copy)
                elif self.path == "/stream.mjpg":
                    self.send_response(200)
                    self.send_header("Age", "0")
                    self.send_header("Cache-Control", "no-cache, private")
                    self.send_header("Pragma", "no-cache")
                    self.send_header("Content-Type", "multipart/x-mixed-replace; boundary=FRAME")
                    self.end_headers()
                    try:
                        while True:
                            with parent._lock:
                                jpg = parent._latest_jpeg
                            if jpg is None:
                                time.sleep(0.03)
                                continue
                            self.wfile.write(b"--FRAME\r\n")
                            self.wfile.write(b"Content-Type: image/jpeg\r\n")
                            self.wfile.write(f"Content-Length: {len(jpg)}\r\n\r\n".encode("ascii"))
                            self.wfile.write(jpg)
                            self.wfile.write(b"\r\n")
                            time.sleep(0.033)
                    except (BrokenPipeError, ConnectionResetError, OSError):
                        pass
                else:
                    self.send_error(404)

        self._server = ThreadingHTTPServer((self._cfg.host, self._cfg.port), Handler)
        self._server.daemon_threads = True
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)
        self._thread.start()

    def update(self, frame: np.ndarray, status: dict[str, Any]) -> None:
        if not self._cfg.enabled:
            return
        ok, buf = cv2.imencode(
            ".jpg",
            frame,
            [int(cv2.IMWRITE_JPEG_QUALITY), int(self._cfg.jpeg_quality)],
        )
        with self._lock:
            if ok:
                self._latest_jpeg = buf.tobytes()
            self._latest_status = status

    def stop(self) -> None:
        if self._server is not None:
            self._server.shutdown()
            self._server.server_close()
            self._server = None
        if self._thread is not None:
            self._thread.join(timeout=1.0)
            self._thread = None
