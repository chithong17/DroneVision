#!/usr/bin/env python3
"""Bộ điều khiển tự hành ĐA TẦNG 3D (THUẦN CAMERA FPV + VFH+) cho Sảnh Penrose ĐH FPT.

Tính năng:
- Chọn Điểm Giao Hàng (Tầng 1, Tầng 2 P.201 / P.205, Tầng 3 P.301, Tầng 4 P.402)
  và Điểm Quay Về (Home H1 / H2) trực tiếp trên Web Dashboard (http://localhost:8000).
- Giao Tầng 1: dùng thuật toán VFH+ 24-bin FPV né standee/bàn/cây/sinh viên.
- Giao Tầng 2/3/4: tự bay lên trong lòng giếng trời -> tiến vào ban công tầng đích ->
  hạ cánh thả hàng -> lùi ra giếng trời -> hạ về điểm Home đã chọn!
"""

from __future__ import annotations

import argparse
import json
import math
import queue
import sys
import threading
import time
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import cv2
import numpy as np
import onnxruntime as ort

DRONEPI_ROOT = Path("/mnt/d/FPTDocuments/Semester_8/Drone/DronePi")
if str(DRONEPI_ROOT) not in sys.path:
    sys.path.insert(0, str(DRONEPI_ROOT))

from gz.msgs10.boolean_pb2 import Boolean
from gz.msgs10.image_pb2 import Image
from gz.msgs10.odometry_pb2 import Odometry
from gz.msgs10.pose_pb2 import Pose
from gz.msgs10.twist_pb2 import Twist
from gz.transport13 import Node

from src.config_loader import ArucoConfig
from src.vision.aruco_tracker import ArucoDetection, ArucoTracker


@dataclass(frozen=True)
class LandingPad:
    key: str
    label: str
    floor: int
    x: float
    y: float
    z: float
    entry_x: float  # Điểm cửa ngõ trong lòng giếng trời trước khi vào ban công
    entry_y: float
    marker_id: int


WORLD_CONFIGS: Dict[str, Dict[str, Any]] = {
    "penrose": {
        "gz_world": "fpt_penrose",
        "title": "FPT University Penrose (4 tầng)",
        "floor_height": 3.4,
        "max_floor": 4,
        "atrium_clamp_x": 3.0,
        "homes": {
            "H1": LandingPad("H1", "Tầng 1 — Home H1 (Sảnh Nam)", 1, 0.0, -5.5, 0.0, 0.0, -5.5, 1),
            "H2": LandingPad("H2", "Tầng 1 — Home H2 (Góc Thang Máy)", 1, 3.0, -5.0, 0.0, 2.5, -5.0, 2),
        },
        "deliveries": {
            "F1_NORTH": LandingPad("F1_NORTH", "Tầng 1 — Cuối Sảnh Bắc (ID 0)", 1, 0.0, 5.5, 0.0, 0.0, 5.5, 0),
            "F2_EAST": LandingPad("F2_EAST", "Tầng 2 — Ban công Đông P.201 (ID 3)", 2, 5.1, 1.5, 3.4, 2.4, 1.5, 3),
            "F2_WEST": LandingPad("F2_WEST", "Tầng 2 — Ban công Tây P.205 (ID 4)", 2, -5.1, -1.0, 3.4, -2.4, -1.0, 4),
            "F3_EAST": LandingPad("F3_EAST", "Tầng 3 — Ban công Đông P.301 (ID 5)", 3, 5.1, -2.5, 6.8, 2.4, -2.5, 5),
            "F4_WEST": LandingPad("F4_WEST", "Tầng 4 — Ban công Tây P.402 (ID 6)", 4, -5.1, 2.0, 10.2, -2.4, 2.0, 6),
        },
    },
    "atrium5": {
        "gz_world": "fpt_atrium_5floors",
        "title": "Atrium 5 Tầng (atrium-five-floors.glb)",
        "floor_height": 3.5,
        "max_floor": 5,
        "atrium_clamp_x": 4.5,
        "homes": {
            "H1": LandingPad("H1", "Tầng 1 — Home H1 (Giữa Sảnh)", 1, 0.0, 0.0, 0.0, 0.0, 0.0, 1),
            "H2": LandingPad("H2", "Tầng 1 — Home H2 (Đầu Sảnh Nam)", 1, 0.0, -5.0, 0.0, 0.0, -5.0, 2),
        },
        "deliveries": {
            "F1": LandingPad("F1", "Tầng 1 — Hành lang T1 (cạnh người nhận)", 1, 8.0, 0.2, 0.0, 5.2, 0.2, 0),
            "F2": LandingPad("F2", "Tầng 2 — Hành lang T2 (z=3.5m)", 2, 8.0, 0.2, 3.5, 5.2, 0.2, 3),
            "F3": LandingPad("F3", "Tầng 3 — Hành lang T3 (z=7.0m)", 3, 8.0, 0.2, 7.0, 5.2, 0.2, 5),
            "F4": LandingPad("F4", "Tầng 4 — Hành lang T4 (z=10.5m)", 4, 8.0, 0.2, 10.5, 5.2, 0.2, 6),
            "F5": LandingPad("F5", "Tầng 5 — Hành lang T5 (z=14.0m)", 5, 8.0, 0.2, 14.0, 5.2, 0.2, 4),
        },
    },
}

HOME_PADS: Dict[str, LandingPad] = WORLD_CONFIGS["penrose"]["homes"]
DELIVERY_PADS: Dict[str, LandingPad] = WORLD_CONFIGS["penrose"]["deliveries"]
ACTIVE_GZ_WORLD = "fpt_penrose"
ACTIVE_WORLD_TITLE = WORLD_CONFIGS["penrose"]["title"]
ACTIVE_FLOOR_H = 3.4
ACTIVE_MAX_FLOOR = 4
ACTIVE_ATRIUM_CLAMP_X = 3.0

CRUISE_ALT_F1 = 1.15
ESCAPE_ALT_F1 = 2.45
BALCONY_CLEARANCE_Z = 1.75
LAND_CLEARANCE_Z = 0.16


@dataclass
class VfhResult:
    densities: np.ndarray
    blocked: np.ndarray
    chosen_bin: Optional[int]
    steer_rel_rad: float
    steer_world_rad: float
    all_blocked: bool
    center_clear: bool
    boxes: List[Tuple[int, int, int, int]]
    roi_y1: int
    roi_y2: int
    depth_vis: Optional[np.ndarray] = None  # Bản đồ chiều sâu màu INFERNO để hiển thị lên Web HUD
    max_inv_depth: float = 0.0


def _clamp(val: float, limit: float) -> float:
    return max(-limit, min(limit, val))


def _wrap_angle(rad: float) -> float:
    return math.atan2(math.sin(rad), math.cos(rad))


def _quat_to_euler(w: float, x: float, y: float, z: float) -> Tuple[float, float, float]:
    sinr_cosp = 2.0 * (w * x + y * z)
    cosr_cosp = 1.0 - 2.0 * (x * x + y * y)
    roll = math.atan2(sinr_cosp, cosr_cosp)

    sinp = max(-1.0, min(1.0, 2.0 * (w * y - z * x)))
    pitch = math.asin(sinp)

    siny_cosp = 2.0 * (w * z + x * y)
    cosy_cosp = 1.0 - 2.0 * (y * y + z * z)
    yaw = math.atan2(siny_cosp, cosy_cosp)
    return roll, pitch, yaw


MIDAS_MODEL_PATH = Path("/mnt/d/FPTDocuments/Semester_8/Drone/DroneSim/models/midas_v21_small_256.onnx")


class VfhPlusFpvPlanner:
    """Bộ lập kế hoạch tránh vật cản VFH+ 24-bin dùng AI Monocular Depth (Intel MiDaS v2.1 Small ONNX).

    Ưu điểm vượt trội so với lọc màu HSV:
    - Thấy được MỌI vật cản bất kể màu sắc (lan can xám, tường trắng, cột, người áo trắng, standee, cây).
    - Phân biệt rõ vật GẦN (inv_depth cao) vs vật XA (inv_depth thấp), không né nhầm vật ở xa hơn điểm giao!
    """

    def __init__(
        self,
        num_bins: int = 24,
        hfov_rad: float = 1.45,
        tau_high: float = 0.28,
        tau_low: float = 0.15,
        inflate_bins: int = 2,
    ) -> None:
        self.num_bins = num_bins
        self.hfov_rad = hfov_rad
        self.tau_high = tau_high
        self.tau_low = tau_low
        self.inflate_bins = inflate_bins
        self._bin_blocked = np.zeros(num_bins, dtype=bool)
        self._prev_steer_world: Optional[float] = None
        self.bin_angles = np.linspace(hfov_rad / 2.0, -hfov_rad / 2.0, num_bins)

        self._mean = np.array([0.485, 0.456, 0.406], dtype=np.float32)
        self._std = np.array([0.229, 0.224, 0.225], dtype=np.float32)
        self._sess: Optional[ort.InferenceSession] = None
        self._input_name: str = ""
        if MIDAS_MODEL_PATH.exists():
            so = ort.SessionOptions()
            so.intra_op_num_threads = 4
            self._sess = ort.InferenceSession(str(MIDAS_MODEL_PATH), sess_options=so, providers=["CPUExecutionProvider"])
            self._input_name = self._sess.get_inputs()[0].name
            print(f"[VFH+ AI Depth] Đã nạp model Intel MiDaS v2.1 Small: {MIDAS_MODEL_PATH.name}")
        else:
            print(f"[VFH+ AI Depth] Cảnh báo: không thấy {MIDAS_MODEL_PATH}, chạy fallback.")

    def reset(self) -> None:
        self._bin_blocked[:] = False
        self._prev_steer_world = None

    def _predict_inv_depth(self, bgr: np.ndarray) -> np.ndarray:
        """Trả về bản đồ nghịch đảo khoảng cách (256x256 float32); giá trị càng lớn = vật càng GẦN."""
        rgb = cv2.resize(cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB), (256, 256), interpolation=cv2.INTER_AREA)
        inp = (rgb.astype(np.float32) / 255.0 - self._mean) / self._std
        blob = np.transpose(inp, (2, 0, 1))[None, ...]
        out = self._sess.run(None, {self._input_name: blob})[0]
        return np.squeeze(out).astype(np.float32)

    def plan(
        self,
        bgr: np.ndarray,
        drone_yaw: float,
        target_world_yaw: float,
        drone_z: float = 1.15,
        dist_to_goal: float = 10.0,
    ) -> VfhResult:
        h, w = bgr.shape[:2]
        # Dải tầm bay phía trước mũi drone: bỏ trần cao (top 20%) và bỏ mặt sàn ngay dưới chân (bottom 26%)
        y1_frac = 0.20
        y2_frac = 0.56 if drone_z > 2.10 else 0.74
        y1 = int(h * y1_frac)
        y2 = int(h * y2_frac)

        if self._sess is None:
            empty = np.zeros(self.num_bins, dtype=np.float32)
            return VfhResult(empty, np.zeros(self.num_bins, dtype=bool), self.num_bins // 2, 0.0, drone_yaw, False, True, [], y1, y2)

        inv_depth = self._predict_inv_depth(bgr)  # shape (256, 256)
        dh, dw = inv_depth.shape
        dy1, dy2 = int(dh * y1_frac), int(dh * y2_frac)
        roi_d = inv_depth[dy1:dy2, :]

        # Ngưỡng inv_depth đã hiệu chỉnh thực tế trên MiDaS v2.1 Small cho atrium-five-floors:
        # Sảnh trống max ~689 | Lan can xám sát mũi ~751+ | Standee/vật cản cách 1.1m ~1288
        base_close_thresh = 715.0
        if dist_to_goal < 2.2:
            # Khi đích ở gần (< 2.2m), nâng ngưỡng lên để KHÔNG né vật nằm phía sau điểm giao hàng!
            base_close_thresh += (2.2 - dist_to_goal) * 140.0

        p20 = float(np.percentile(roi_d, 20))
        close_thresh = max(base_close_thresh, p20 + 220.0)
        max_inv = float(np.max(roi_d))

        # Mặt nạ vật cản gần từ AI Depth Map
        near_mask_small = (roi_d >= close_thresh).astype(np.uint8) * 255
        near_mask_small = cv2.morphologyEx(near_mask_small, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
        near_mask_small = cv2.morphologyEx(near_mask_small, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))

        # Trích xuất bounding box các vật cản GẦN (scale về kích thước ảnh gốc 640x480)
        contours, _ = cv2.findContours(near_mask_small, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        boxes: List[Tuple[int, int, int, int]] = []
        sx = w / float(dw)
        sy = (y2 - y1) / float(max(dy2 - dy1, 1))
        min_area_small = int(dw * (dy2 - dy1) * 0.014)
        for cnt in contours:
            if cv2.contourArea(cnt) < min_area_small:
                continue
            bx, by, bw, bh = cv2.boundingRect(cnt)
            boxes.append((int(bx * sx), int(by * sy + y1), int((bx + bw) * sx), int((by + bh) * sy + y1)))

        # Tạo bản đồ nhiệt INFERNO thu nhỏ để hiển thị trên Web HUD (Vàng/Trắng = Sát mũi, Đỏ = Gần, Tím/Đen = Xa)
        d_norm = np.clip((inv_depth - 100.0) / 1100.0, 0.0, 1.0)
        depth_vis = cv2.applyColorMap((d_norm * 255).astype(np.uint8), cv2.COLORMAP_INFERNO)

        # Xây dựng Polar Histogram 24-bin từ độ sâu AI (mỗi bin lấy tỉ lệ pixel gần + độ gần cực đại)
        densities = np.zeros(self.num_bins, dtype=np.float32)
        bin_w = dw / float(self.num_bins)
        for i in range(self.num_bins):
            xs = int(round(i * bin_w))
            xe = max(xs + 1, int(round((i + 1) * bin_w)))
            col_mask = near_mask_small[:, xs:xe]
            col_depth = roi_d[:, xs:xe]
            occ_ratio = float(np.count_nonzero(col_mask)) / float(max(col_mask.size, 1))
            # Nếu có điểm sát rạt mũi drone (> close_thresh + 160) -> tăng trọng số mạnh
            p90 = float(np.percentile(col_depth, 90))
            prox_boost = _clamp((p90 - close_thresh) / 260.0, 1.0) if p90 > close_thresh else 0.0
            densities[i] = max(occ_ratio, prox_boost * 0.75)

        smooth = densities.copy()
        if self.num_bins >= 3:
            smooth[1:-1] = 0.2 * densities[:-2] + 0.6 * densities[1:-1] + 0.2 * densities[2:]

        for i in range(self.num_bins):
            if self._bin_blocked[i]:
                if smooth[i] < self.tau_low:
                    self._bin_blocked[i] = False
            else:
                if smooth[i] > self.tau_high:
                    self._bin_blocked[i] = True

        inflated = self._bin_blocked.copy()
        for i in range(self.num_bins):
            if self._bin_blocked[i]:
                lo = max(0, i - self.inflate_bins)
                hi = min(self.num_bins, i + self.inflate_bins + 1)
                inflated[lo:hi] = True

        min_gap_bins = 4
        navigable = np.zeros(self.num_bins, dtype=bool)
        idx = 0
        while idx < self.num_bins:
            if inflated[idx]:
                idx += 1
                continue
            start = idx
            while idx < self.num_bins and not inflated[idx]:
                idx += 1
            if (idx - start) >= min_gap_bins:
                navigable[start:idx] = True
        inflated = ~navigable

        best_bin: Optional[int] = None
        best_cost = float("inf")
        for i in range(self.num_bins):
            if inflated[i]:
                continue
            rel_ang = float(self.bin_angles[i])
            cand_world = _wrap_angle(drone_yaw + rel_ang)
            d_target = abs(_wrap_angle(cand_world - target_world_yaw))
            d_curr = abs(rel_ang)
            d_prev = (
                abs(_wrap_angle(cand_world - self._prev_steer_world))
                if self._prev_steer_world is not None
                else 0.0
            )
            near_wall = (i > 0 and inflated[i - 1]) or (i < self.num_bins - 1 and inflated[i + 1])
            edge_penalty = (0.35 if near_wall else 0.0) + (0.20 if (i == 0 or i == self.num_bins - 1) else 0.0)
            cost = 2.0 * d_target + 0.7 * d_curr + 2.6 * d_prev + edge_penalty
            if cost < best_cost:
                best_cost = cost
                best_bin = i

        mid_lo = self.num_bins // 2 - 2
        mid_hi = self.num_bins // 2 + 2
        center_clear = not bool(np.any(inflated[mid_lo:mid_hi]))

        if best_bin is None:
            return VfhResult(smooth, inflated, None, 0.0, drone_yaw, True, False, boxes, y1, y2, depth_vis, max_inv)

        steer_rel = float(self.bin_angles[best_bin])
        steer_world = _wrap_angle(drone_yaw + steer_rel)
        self._prev_steer_world = steer_world
        return VfhResult(smooth, inflated, best_bin, steer_rel, steer_world, False, center_clear, boxes, y1, y2, depth_vis, max_inv)


class MultiFloorWebServer:
    """Web Monitor (cổng 8000) có Dropdown chọn Tầng/Điểm giao hàng & Điểm quay về Home."""

    def __init__(self, host: str = "0.0.0.0", port: int = 8000) -> None:
        self._host = host
        self._port = port
        self._lock = threading.Lock()
        self._latest_jpeg: Optional[bytes] = None
        self._latest_status: dict[str, Any] = {"state": "IDLE"}
        self._cmd_queue: "queue.Queue[dict[str, Any]]" = queue.Queue()
        self._server: Optional[ThreadingHTTPServer] = None
        self._thread: Optional[threading.Thread] = None

    def pop_command(self) -> Optional[dict[str, Any]]:
        try:
            return self._cmd_queue.get_nowait()
        except queue.Empty:
            return None

    def _build_html(self) -> str:
        delivery_opts = "\n".join(
            f'<option value="{p.key}">{p.label}</option>' for p in DELIVERY_PADS.values()
        )
        home_opts = "\n".join(
            f'<option value="{p.key}">{p.label}</option>' for p in HOME_PADS.values()
        )
        return f"""<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>FPT Penrose — Drone Giao Hàng Đa Tầng</title>
  <style>
    body {{ margin: 0; font-family: system-ui, sans-serif; background: #0f172a; color: #e2e8f0; }}
    header {{ padding: 12px 20px; background: #1e293b; display: flex; justify-content: space-between; align-items: center; }}
    main {{ display: grid; grid-template-columns: minmax(340px, 1fr) 360px; gap: 16px; padding: 16px; max-width: 1280px; margin: 0 auto; }}
    @media (max-width: 900px) {{ main {{ grid-template-columns: 1fr; }} }}
    .card {{ background: #1e293b; border-radius: 10px; padding: 14px; box-shadow: 0 2px 10px rgba(0,0,0,0.3); }}
    img {{ width: 100%; border-radius: 8px; display: block; background: #000; }}
    label {{ display: block; font-size: 12px; color: #94a3b8; margin: 8px 0 4px; font-weight: 600; }}
    select {{ width: 100%; padding: 9px 10px; border-radius: 8px; border: 1px solid #334155; background: #0f172a; color: #f8fafc; font-size: 13px; }}
    .controls {{ display: grid; grid-template-columns: 1fr 1fr; gap: 8px; margin-top: 12px; }}
    button {{ border: 0; border-radius: 8px; padding: 10px 12px; font-weight: 700; font-size: 13px; cursor: pointer; color: #fff; }}
    .btn-start {{ background: #16a34a; grid-column: span 2; font-size: 14px; padding: 12px; }}
    .btn-reset {{ background: #475569; }}
    .btn-stop {{ background: #dc2626; }}
    .badge {{ padding: 4px 12px; border-radius: 999px; background: #ea580c; font-size: 12px; font-weight: 700; }}
    .toast {{ font-size: 12px; color: #fbbf24; min-height: 18px; margin: 8px 0; }}
    pre {{ font-size: 12px; white-space: pre-wrap; margin: 0; color: #93c5fd; max-height: 300px; overflow-y: auto; }}
  </style>
</head>
<body>
  <header>
    <strong>FPT University Penrose — Giao Hàng Đa Tầng (FPV VFH+)</strong>
    <span class="badge" id="stateBadge">IDLE</span>
  </header>
  <main>
    <div class="card">
      <img src="/stream.mjpg" alt="FPV Stream" />
    </div>
    <div class="card">
      <h3 style="margin:0 0 6px 0">Chọn Lộ Trình Giao Hàng</h3>
      <label for="deliverySel">Điểm giao hàng:</label>
      <select id="deliverySel">{delivery_opts}</select>
      <label for="homeSel">Điểm quay về (Home):</label>
      <select id="homeSel">{home_opts}</select>
      <div class="controls">
        <button class="btn-start" onclick="startMission()">▶ Bắt đầu Giao Hàng theo lựa chọn</button>
        <button class="btn-reset" onclick="resetDrone()">↺ Reset về Home</button>
        <button class="btn-stop" onclick="sendCmd({{action:'failsafe'}})">■ FAILSAFE</button>
      </div>
      <div class="toast" id="toast"></div>
      <h3 style="margin:4px 0 6px 0">Telemetry / Trạng thái</h3>
      <pre id="statusBox">Đang kết nối...</pre>
    </div>
  </main>
  <script>
    async function sendCmd(payload) {{
      const toast = document.getElementById('toast');
      try {{
        const res = await fetch('/api/command', {{
          method: 'POST',
          headers: {{ 'Content-Type': 'application/json' }},
          body: JSON.stringify(payload)
        }});
        const data = await res.json();
        toast.textContent = data.message || 'OK';
        pollStatus();
      }} catch (e) {{
        toast.textContent = 'Lỗi kết nối';
      }}
    }}
    function startMission() {{
      const delivery = document.getElementById('deliverySel').value;
      const home = document.getElementById('homeSel').value;
      sendCmd({{ action: 'start', delivery, home }});
    }}
    function resetDrone() {{
      const home = document.getElementById('homeSel').value;
      sendCmd({{ action: 'reset', home }});
    }}
    async function pollStatus() {{
      try {{
        const res = await fetch('/status');
        const data = await res.json();
        document.getElementById('stateBadge').textContent = data.state || 'IDLE';
        document.getElementById('statusBox').textContent = JSON.stringify(data, null, 2);
      }} catch (e) {{
        document.getElementById('stateBadge').textContent = 'OFFLINE';
      }}
    }}
    setInterval(pollStatus, 400);
    pollStatus();
  </script>
</body>
</html>"""

    def start(self) -> None:
        parent = self
        html_bytes = self._build_html().encode("utf-8")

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
                    body = json.loads(self.rfile.read(min(length, 4096)).decode("utf-8") or "{}")
                except (ValueError, json.JSONDecodeError):
                    self._send_json(400, {"ok": False, "message": "JSON không hợp lệ"})
                    return
                parent._cmd_queue.put(body)
                self._send_json(200, {"ok": True, "message": f"Đã nhận lệnh: {body.get('action', '').upper()}"})

            def do_GET(self) -> None:
                if self.path in ("/", "/index.html"):
                    self.send_response(200)
                    self.send_header("Content-Type", "text/html; charset=utf-8")
                    self.send_header("Content-Length", str(len(html_bytes)))
                    self.end_headers()
                    self.wfile.write(html_bytes)
                elif self.path == "/status":
                    with parent._lock:
                        copy = dict(parent._latest_status)
                    self._send_json(200, copy)
                elif self.path == "/stream.mjpg":
                    self.send_response(200)
                    self.send_header("Cache-Control", "no-cache, private")
                    self.send_header("Content-Type", "multipart/x-mixed-replace; boundary=FRAME")
                    self.end_headers()
                    try:
                        while True:
                            with parent._lock:
                                jpg = parent._latest_jpeg
                            if jpg is None:
                                time.sleep(0.03)
                                continue
                            self.wfile.write(b"--FRAME\r\nContent-Type: image/jpeg\r\n")
                            self.wfile.write(f"Content-Length: {len(jpg)}\r\n\r\n".encode("ascii"))
                            self.wfile.write(jpg)
                            self.wfile.write(b"\r\n")
                            time.sleep(0.033)
                    except (BrokenPipeError, ConnectionResetError, OSError):
                        pass
                else:
                    self.send_error(404)

        self._server = ThreadingHTTPServer((self._host, self._port), Handler)
        self._server.daemon_threads = True
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)
        self._thread.start()

    def update(self, frame: np.ndarray, status: dict[str, Any]) -> None:
        ok, buf = cv2.imencode(".jpg", frame, [int(cv2.IMWRITE_JPEG_QUALITY), 80])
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


class PenroseMultiFloorAutopilot:
    """Bộ điều khiển giao hàng đa tầng (Tầng 1..4) trong Sảnh Penrose ĐH FPT."""

    def __init__(self, delivery_key: str = "F2_EAST", home_key: str = "H1", auto_start: bool = False) -> None:
        self.delivery: LandingPad = DELIVERY_PADS.get(delivery_key) or next(iter(DELIVERY_PADS.values()))
        self.home: LandingPad = HOME_PADS.get(home_key) or next(iter(HOME_PADS.values()))

        self._lock = threading.Lock()
        self.pos = [self.home.x, self.home.y, CRUISE_ALT_F1]
        self.roll = 0.0
        self.pitch = 0.0
        self.yaw = math.pi / 2.0
        self.odom_received = False

        self.fpv_frame: Optional[np.ndarray] = None
        self.down_frame: Optional[np.ndarray] = None
        self.fpv_received = False
        self.down_received = False

        self.state = "IDLE"
        self.status_note = "Chờ chọn tầng giao hàng & bấm Start trên Web (http://localhost:8000)"
        self.state_timer: Optional[float] = None
        self.cmd_body = (0.0, 0.0, 0.0, 0.0)

        self._progress_best_dist = 999.0
        self._progress_last_ts = time.monotonic()
        self._escape_until = 0.0
        self._escape_return_state = "TRANSIT_F1"

        self.vfh = VfhPlusFpvPlanner(num_bins=24, hfov_rad=1.45, tau_high=0.22, tau_low=0.11, inflate_bins=2)
        self.last_vfh: Optional[VfhResult] = None
        self.aruco = ArucoTracker(ArucoConfig(enabled=True, marker_size_m=0.62))
        self.last_aruco: Optional[ArucoDetection] = None

        self.node = Node()
        self.pub_cmd = self.node.advertise("/model/delivery_drone/cmd_vel", Twist)
        self.node.subscribe(Odometry, "/model/delivery_drone/odometry", self._on_odom)
        self.node.subscribe(Image, "/drone/fpv_camera", self._on_fpv)
        self.node.subscribe(Image, "/drone/camera", self._on_down)

        if auto_start:
            self.start_mission(delivery_key, home_key)

    def _on_odom(self, msg: Odometry) -> None:
        p = msg.pose.position
        q = msg.pose.orientation
        roll, pitch, yaw = _quat_to_euler(float(q.w), float(q.x), float(q.y), float(q.z))
        with self._lock:
            self.pos = [float(p.x), float(p.y), float(p.z)]
            self.roll = roll
            self.pitch = pitch
            self.yaw = yaw
            self.odom_received = True

    def _decode_image(self, msg: Image) -> Optional[np.ndarray]:
        if msg.width == 0 or msg.height == 0 or not msg.data:
            return None
        arr = np.frombuffer(msg.data, dtype=np.uint8)
        expected = msg.width * msg.height * 3
        if arr.size < expected:
            return None
        return cv2.cvtColor(arr[:expected].reshape((msg.height, msg.width, 3)), cv2.COLOR_RGB2BGR)

    def _on_fpv(self, msg: Image) -> None:
        bgr = self._decode_image(msg)
        if bgr is not None:
            with self._lock:
                self.fpv_frame = bgr
                self.fpv_received = True

    def _on_down(self, msg: Image) -> None:
        bgr = self._decode_image(msg)
        if bgr is not None:
            with self._lock:
                self.down_frame = bgr
                self.down_received = True

    def _send_body_vel(self, vx_b: float, vy_b: float, vz: float, yaw_rate: float) -> None:
        with self._lock:
            roll, pitch = self.roll, self.pitch
        msg = Twist()
        msg.linear.x = float(vx_b)
        msg.linear.y = float(vy_b)
        msg.linear.z = float(vz)
        msg.angular.x = float(_clamp(-roll * 4.5, 3.0))
        msg.angular.y = float(_clamp(-pitch * 4.5, 3.0))
        msg.angular.z = float(yaw_rate)
        self.pub_cmd.publish(msg)
        self.cmd_body = (round(vx_b, 2), round(vy_b, 2), round(vz, 2), round(yaw_rate, 2))

    def _move_world_3d(
        self,
        tx: float,
        ty: float,
        tz: float,
        max_xy: float = 0.85,
        max_z: float = 0.75,
        face_target: bool = True,
        vz_override: Optional[float] = None,
    ) -> Tuple[float, float]:
        with self._lock:
            x, y, z = self.pos
            yaw = self.yaw

        dx, dy, dz = tx - x, ty - y, tz - z
        dist_xy = math.hypot(dx, dy)
        vx_w = _clamp(dx * 0.90, max_xy)
        vy_w = _clamp(dy * 0.90, max_xy)
        cos_y, sin_y = math.cos(yaw), math.sin(yaw)
        vx_b = vx_w * cos_y + vy_w * sin_y
        vy_b = -vx_w * sin_y + vy_w * cos_y
        vz = vz_override if vz_override is not None else _clamp(dz * 1.3, max_z)

        yaw_rate = 0.0
        if face_target and dist_xy > 0.35:
            yaw_err = _wrap_angle(math.atan2(dy, dx) - yaw)
            yaw_rate = _clamp(yaw_err * 1.3, 0.95)
        self._send_body_vel(vx_b, vy_b, vz, yaw_rate)
        return dist_xy, abs(dz)

    def _reset_watchdog(self, now: float) -> None:
        self._progress_best_dist = 999.0
        self._progress_last_ts = now

    def start_mission(self, delivery_key: str, home_key: str) -> None:
        if delivery_key in DELIVERY_PADS:
            self.delivery = DELIVERY_PADS[delivery_key]
        if home_key in HOME_PADS:
            self.home = HOME_PADS[home_key]
        self.vfh.reset()
        self.last_vfh = None
        self.state_timer = None
        self._reset_watchdog(time.monotonic())
        self.state = "TAKEOFF"
        self.status_note = f"Bắt đầu giao hàng -> {self.delivery.label} | Về {self.home.label}"

    def teleport_to_home(self, home_key: Optional[str] = None) -> None:
        """Đưa drone về thẳng vị trí Home đang chọn trong Gazebo mà không cần tắt app."""
        if home_key and home_key in HOME_PADS:
            self.home = HOME_PADS[home_key]
        self._send_body_vel(0, 0, 0, 0)
        req = Pose()
        req.name = "delivery_drone"
        req.position.x = float(self.home.x)
        req.position.y = float(self.home.y)
        req.position.z = float(self.home.z + CRUISE_ALT_F1)
        req.orientation.w = 1.0
        try:
            self.node.request(f"/world/{ACTIVE_GZ_WORLD}/set_pose", req, Pose, Boolean, 1500)
        except Exception:
            pass
        with self._lock:
            self.pos = [self.home.x, self.home.y, self.home.z + CRUISE_ALT_F1]
            self.roll = 0.0
            self.pitch = 0.0
            self.yaw = 0.0

    def handle_web_command(self, body: dict[str, Any]) -> None:
        action = str(body.get("action", "")).lower().strip()
        if action == "start":
            self.start_mission(str(body.get("delivery", self.delivery.key)), str(body.get("home", self.home.key)))
        elif action == "reset":
            self.vfh.reset()
            self.last_vfh = None
            self.state = "IDLE"
            self.teleport_to_home(body.get("home"))
            self.status_note = f"Đã Reset drone về {self.home.label} (sẵn sàng bấm Start)"
        elif action == "failsafe":
            self.state = "FAILSAFE"
            self._send_body_vel(0, 0, 0, 0)
            self.status_note = "FAILSAFE: Dừng lơ lửng khẩn cấp!"

    def _fly_vfh_floor1(self, target_xy: Tuple[float, float], fpv: Optional[np.ndarray], now: float) -> float:
        with self._lock:
            x, y, z = self.pos
            yaw = self.yaw

        dx, dy = target_xy[0] - x, target_xy[1] - y
        dist_xy = math.hypot(dx, dy)
        target_yaw = math.atan2(dy, dx)
        vz = _clamp((CRUISE_ALT_F1 - z) * 1.2, 0.45)

        if dist_xy < self._progress_best_dist - 0.30:
            self._progress_best_dist = dist_xy
            self._progress_last_ts = now

        if fpv is None:
            self._send_body_vel(0.0, 0.0, vz, 0.0)
            return dist_xy

        yaw_to_goal = _wrap_angle(target_yaw - yaw)
        if abs(yaw_to_goal) > 0.70 and self.last_vfh is None:
            self._send_body_vel(0.0, 0.0, vz, _clamp(yaw_to_goal * 1.4, 1.1))
            self._progress_last_ts = now
            return dist_xy

        vfh_res = self.vfh.plan(fpv, yaw, target_yaw, drone_z=z, dist_to_goal=dist_xy)
        self.last_vfh = vfh_res

        if vfh_res.all_blocked or (now - self._progress_last_ts) > 9.0:
            self._escape_return_state = self.state
            self._escape_until = now + 4.5
            self.state = "ESCAPE_CLIMB"
            self.vfh.reset()
            self._reset_watchdog(now)
            self._send_body_vel(-0.20, 0.0, 0.65, 0.0)
            return dist_xy

        if vfh_res.center_clear and abs(yaw_to_goal) < 0.30:
            steer_rel = yaw_to_goal
            fwd = min(0.80, max(0.28, dist_xy * 0.60))
            lat = 0.0
        else:
            steer_rel = vfh_res.steer_rel_rad
            # Ưu tiên lách trái/phải rõ ràng quanh vật cản ở tầm thấp
            fwd = min(0.65, max(0.24, dist_xy * 0.55)) * max(0.30, math.cos(steer_rel))
            lat = _clamp(math.sin(steer_rel) * 0.70, 0.55)

        self._send_body_vel(fwd, lat, vz, _clamp(steer_rel * 1.8, 1.05))
        return dist_xy

    def step(self) -> None:
        now = time.monotonic()
        with self._lock:
            x, y, z = self.pos
            yaw = self.yaw
            fpv = self.fpv_frame.copy() if self.fpv_frame is not None else None
            down = self.down_frame.copy() if self.down_frame is not None else None

        # Quét ArUco dưới bụng tương ứng mục tiêu hiện tại
        in_rtl = self.state in ("RTL_F1", "DESCEND_IN_ATRIUM", "LAND_HOME")
        target_marker = self.home.marker_id if in_rtl else self.delivery.marker_id
        self.last_aruco = None
        if down is not None:
            mks = self.aruco.detect(down, target_id=target_marker)
            if mks:
                self.last_aruco = mks[0]

        # Luôn chạy quét AI Depth VFH+ (mỗi 2 bước để giữ mượt 20Hz) để HUD luôn hiện Depth Map + Bounding Box
        self._hud_tick = getattr(self, "_hud_tick", 0) + 1
        if fpv is not None and self.state not in ("TRANSIT_F1", "RTL_F1") and (self._hud_tick % 2 == 0):
            goal_pad = self.home if in_rtl else self.delivery
            d_goal = math.hypot(goal_pad.x - x, goal_pad.y - y)
            t_yaw = math.atan2(goal_pad.y - y, goal_pad.x - x)
            self.last_vfh = self.vfh.plan(fpv, yaw, t_yaw, drone_z=z, dist_to_goal=d_goal)

        if self.state in ("IDLE", "DONE", "FAILSAFE"):
            self._send_body_vel(0, 0, 0, 0)
            return

        if self.state == "TAKEOFF":
            # Nếu đang nằm ngoài giếng trời (trên ban công) -> kéo nhẹ vào giếng trời trước khi lên/xuống
            safe_x = _clamp(x, ACTIVE_ATRIUM_CLAMP_X)
            target_z = max(z, CRUISE_ALT_F1)
            dxy, dz = self._move_world_3d(safe_x, y, target_z, max_xy=0.55, max_z=0.60, face_target=False)
            self.status_note = f"Cất cánh rời vị trí hiện tại (z={z:.2f}m)"
            if dxy < 0.25 and dz < 0.12:
                self.vfh.reset()
                self.last_vfh = None
                self._reset_watchdog(now)
                if self.delivery.floor == 1:
                    self.state = "TRANSIT_F1"
                else:
                    self.state = "CLIMB_IN_ATRIUM"
            return

        # --- NHÁNH GIAO HÀNG TẦNG 2, 3, 4 (BAY TRONG GIẾNG TRỜI LÊN ĐÚNG TẦNG -> VÀO BAN CÔNG) ---
        if self.state == "CLIMB_IN_ATRIUM":
            target_z = self.delivery.z + BALCONY_CLEARANCE_Z
            # Bay tới điểm cửa ngõ trong giếng trời ở độ cao tầng đích (tránh vướng hành lang tầng dưới)
            dxy, dz = self._move_world_3d(
                self.delivery.entry_x, self.delivery.entry_y, target_z, max_xy=0.85, max_z=0.90, face_target=True
            )
            self.status_note = f"Bay trong giếng trời lên Tầng {self.delivery.floor} (z={z:.2f}/{target_z:.2f}m)"
            if dxy < 0.28 and dz < 0.18:
                self.state = "APPROACH_BALCONY"
            return

        if self.state == "APPROACH_BALCONY":
            target_z = self.delivery.z + BALCONY_CLEARANCE_Z
            dxy, dz = self._move_world_3d(
                self.delivery.x, self.delivery.y, target_z, max_xy=0.60, max_z=0.45, face_target=True
            )
            self.status_note = f"Tiến vào {self.delivery.label} (còn {dxy:.2f}m)"
            if dxy < 0.16 and dz < 0.16:
                self.state = "ALIGN_DELIVERY"
                self.state_timer = None
            return

        # --- NHÁNH GIAO HÀNG TẦNG 1 (BAY THẤP XUYÊN SẢNH DÙNG VFH+ FPV NÉ VẬT CẢN) ---
        if self.state == "TRANSIT_F1":
            dist_xy = self._fly_vfh_floor1((self.delivery.x, self.delivery.y), fpv, now)
            deg = math.degrees(self.last_vfh.steer_rel_rad) if self.last_vfh else 0.0
            self.status_note = f"VFH+ FPV Tầng 1 tới {self.delivery.key} (còn {dist_xy:.2f}m, lái {deg:+.0f}°)"
            if dist_xy < 0.50 or (dist_xy < 1.0 and self.last_aruco is not None):
                self.state = "ALIGN_DELIVERY"
                self.state_timer = None
            return

        if self.state == "ESCAPE_CLIMB":
            goal = self.home if self._escape_return_state == "RTL_F1" else self.delivery
            dx, dy = goal.x - x, goal.y - y
            yaw_err = _wrap_angle(math.atan2(dy, dx) - yaw)
            vz = _clamp((ESCAPE_ALT_F1 - z) * 1.5, 0.70)
            fwd = -0.20 if z < ESCAPE_ALT_F1 - 0.35 else (0.75 if abs(yaw_err) < 0.6 else 0.15)
            self._send_body_vel(fwd, 0.0, vz, _clamp(yaw_err * 1.4, 1.0))
            self.status_note = f"3D ESCAPE: Vượt vật cản (z={z:.2f}/{ESCAPE_ALT_F1:.2f}m)"
            if now >= self._escape_until and z >= ESCAPE_ALT_F1 - 0.30:
                self.state = self._escape_return_state
                self._reset_watchdog(now)
            return

        # --- HẠ CÁNH & THẢ HÀNG TẠI ĐIỂM ĐÍCH (DÙNG CHUNG MỌI TẦNG) ---
        if self.state == "ALIGN_DELIVERY":
            target_z = self.delivery.z + (BALCONY_CLEARANCE_Z if self.delivery.floor >= 2 else CRUISE_ALT_F1)
            dxy, _ = self._move_world_3d(self.delivery.x, self.delivery.y, target_z, max_xy=0.55, face_target=False)
            if dxy < 0.24:
                if self.state_timer is None:
                    self.state_timer = now
                held = now - self.state_timer
                self.status_note = f"Căn tâm {self.delivery.label} ({held:.1f}/0.8s)"
                if held >= 0.8:
                    self.state = "DESCEND_DELIVERY"
                    self.state_timer = None
            elif dxy > 0.32:
                self.state_timer = None
                self.status_note = f"Đang căn tâm {self.delivery.label} (d={dxy:.2f}m)"
            else:
                self.status_note = f"Đang căn tâm {self.delivery.label} (d={dxy:.2f}m)"
            return

        if self.state == "DESCEND_DELIVERY":
            land_z = self.delivery.z + LAND_CLEARANCE_Z
            self._move_world_3d(self.delivery.x, self.delivery.y, land_z, max_xy=0.35, face_target=False, vz_override=-0.38)
            self.status_note = f"Đang hạ cánh tại Tầng {self.delivery.floor} (z={z:.2f}m)"
            if z <= land_z + 0.05:
                self.state = "DROP_PACKAGE"
                self.state_timer = now
                self._send_body_vel(0, 0, 0, 0)
            return

        if self.state == "DROP_PACKAGE":
            self._send_body_vel(0, 0, 0, 0)
            elapsed = now - (self.state_timer or now)
            self.status_note = f"Đang mở chốt THẢ HÀNG tại {self.delivery.label} ({elapsed:.1f}/2.0s)"
            if elapsed >= 2.0:
                self.state = "EXIT_BALCONY" if self.delivery.floor >= 2 else "CLIMB_AFTER_DROP"
                self.state_timer = None
            return

        # --- QUAY VỀ ĐIỂM HOME ĐÃ CHỌN (H1 HOẶC H2) ---
        if self.state == "EXIT_BALCONY":
            target_z = self.delivery.z + BALCONY_CLEARANCE_Z
            # Lên độ cao an toàn trước rồi lùi hẳn ra cửa ngõ giếng trời (không vướng lan can!)
            if z < target_z - 0.18:
                self._move_world_3d(self.delivery.x, self.delivery.y, target_z, max_xy=0.30, max_z=0.65, face_target=False)
                self.status_note = f"Nâng độ cao rời ban công Tầng {self.delivery.floor} (z={z:.2f}m)"
            else:
                dxy, _ = self._move_world_3d(self.delivery.entry_x, self.delivery.entry_y, target_z, max_xy=0.75, face_target=True)
                self.status_note = f"Lùi ra giữa giếng trời (còn {dxy:.2f}m)"
                if dxy < 0.25:
                    self.state = "DESCEND_IN_ATRIUM"
            return

        if self.state == "DESCEND_IN_ATRIUM":
            # Bay ngang trong giếng trời cao (an toàn trên đầu mọi vật cản tầng 1) tới thẳng trên điểm Home rồi hạ xuống!
            safe_transit_z = max(2.6, self.delivery.z + 0.5) if math.hypot(self.home.x - x, self.home.y - y) > 0.6 else CRUISE_ALT_F1
            dxy, dz = self._move_world_3d(self.home.x, self.home.y, safe_transit_z, max_xy=0.90, max_z=0.90, face_target=True)
            self.status_note = f"Về {self.home.label} qua giếng trời (d={dxy:.2f}m, z={z:.2f}m)"
            if dxy < 0.25 and z <= CRUISE_ALT_F1 + 0.25:
                self.state = "LAND_HOME"
            return

        if self.state == "CLIMB_AFTER_DROP":
            vz = _clamp((CRUISE_ALT_F1 - z) * 1.2, 0.50)
            self._send_body_vel(0, 0, vz, 0)
            self.status_note = f"Rời bãi đáp -> chuẩn bị quay về {self.home.label}"
            if z >= CRUISE_ALT_F1 - 0.08:
                self.vfh.reset()
                self.last_vfh = None
                self._reset_watchdog(now)
                self.state = "RTL_F1"
            return

        if self.state == "RTL_F1":
            dist_xy = self._fly_vfh_floor1((self.home.x, self.home.y), fpv, now)
            self.status_note = f"VFH+ FPV quay về {self.home.label} (còn {dist_xy:.2f}m)"
            if dist_xy < 0.50 or (dist_xy < 1.0 and self.last_aruco is not None):
                self.state = "LAND_HOME"
            return

        if self.state == "LAND_HOME":
            land_z = self.home.z + LAND_CLEARANCE_Z
            self._move_world_3d(self.home.x, self.home.y, land_z, max_xy=0.40, face_target=False, vz_override=-0.38)
            self.status_note = f"Đang hạ cánh về {self.home.label} (z={z:.2f}m)"
            if z <= land_z + 0.05:
                self.state = "DONE"
                self._send_body_vel(0, 0, 0, 0)
                self.status_note = f"HOÀN THÀNH GIAO HÀNG ({self.delivery.key} -> {self.home.key})!"

    def render_monitor_frame(self) -> np.ndarray:
        with self._lock:
            x, y, z = self.pos
            fpv = self.fpv_frame.copy() if self.fpv_frame is not None else None
            down = self.down_frame.copy() if self.down_frame is not None else None

        if fpv is None:
            canvas = np.full((480, 640, 3), (20, 26, 40), dtype=np.uint8)
            cv2.putText(canvas, "Dang cho anh tu /drone/fpv_camera...", (110, 240), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 220, 255), 2)
            return canvas

        canvas = fpv
        h, w = canvas.shape[:2]
        res = self.last_vfh
        if res is not None:
            for x1, y1, x2, y2 in res.boxes:
                cv2.rectangle(canvas, (x1, y1), (x2, y2), (0, 80, 255), 2)
                cv2.putText(canvas, "NEAR OBS", (x1, max(res.roi_y1 + 14, y1 - 4)), cv2.FONT_HERSHEY_SIMPLEX, 0.42, (0, 80, 255), 2)
            n = len(res.densities)
            bin_w = w / float(n)
            for i in range(n):
                bx1, bx2 = int(i * bin_w) + 1, int((i + 1) * bin_w) - 1
                bh = max(4, int(min(1.0, res.densities[i] * 2.5) * 64))
                col = (0, 255, 255) if res.chosen_bin == i else ((0, 55, 235) if res.blocked[i] else (40, 200, 90))
                cv2.rectangle(canvas, (bx1, h - 8 - bh), (bx2, h - 8), col, -1)
            if res.chosen_bin is not None and self.state not in ("ALIGN_DELIVERY", "DESCEND_DELIVERY", "DROP_PACKAGE", "LAND_HOME", "DONE"):
                target_x = int((res.chosen_bin + 0.5) * bin_w)
                cv2.arrowedLine(canvas, (w // 2, h - 82), (target_x, h - 175), (0, 255, 255), 4, tipLength=0.28)
                deg = math.degrees(res.steer_rel_rad)
                if deg > 8.0:
                    dir_lbl = f"<< NE TRAI ({deg:+.0f} deg)"
                elif deg < -8.0:
                    dir_lbl = f"NE PHAI >> ({deg:+.0f} deg)"
                else:
                    dir_lbl = f"DI THANG ({deg:+.0f} deg)"
                cv2.putText(canvas, dir_lbl, (max(10, target_x - 95), h - 185), cv2.FONT_HERSHEY_SIMPLEX, 0.58, (0, 255, 255), 2)

        # Góc trên trái hiển thị bản đồ chiều sâu AI (MiDaS Depth Map: Vàng/Đỏ = Gần, Tím/Đen = Xa)
        if res is not None and res.depth_vis is not None:
            d_thumb = cv2.resize(res.depth_vis, (150, 112))
            cv2.putText(d_thumb, "AI DEPTH", (6, 18), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (255, 255, 255), 1)
            canvas[58:170, 8:158] = d_thumb
            cv2.rectangle(canvas, (8, 58), (158, 170), (0, 215, 255), 2)

        if down is not None:
            thumb = cv2.resize(down, (150, 112))
            if self.last_aruco is not None:
                cv2.putText(thumb, f"ID {self.last_aruco.marker_id}", (6, 22), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 2)
            canvas[58:170, w - 158 : w - 8] = thumb
            cv2.rectangle(canvas, (w - 158, 58), (w - 8, 170), (0, 255, 180), 2)

        cur_floor = max(1, min(ACTIVE_MAX_FLOOR, int(z / ACTIVE_FLOOR_H) + 1))
        cv2.rectangle(canvas, (0, 0), (w, 52), (12, 18, 32), -1)
        cv2.putText(
            canvas,
            f"PENROSE T{cur_floor} | {self.state} | {self.delivery.key}->{self.home.key}",
            (10, 21),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.50,
            (0, 255, 180),
            2,
        )
        cv2.putText(
            canvas,
            f"POS: ({x:+.2f}, {y:+.2f}, z={z:.2f}m) | fwd={self.cmd_body[0]:+.2f} lat={self.cmd_body[1]:+.2f} vz={self.cmd_body[2]:+.2f}",
            (10, 42),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.43,
            (210, 225, 240),
            1,
        )
        return canvas


def main() -> None:
    global HOME_PADS, DELIVERY_PADS, ACTIVE_GZ_WORLD, ACTIVE_WORLD_TITLE, ACTIVE_FLOOR_H, ACTIVE_MAX_FLOOR, ACTIVE_ATRIUM_CLAMP_X
    parser = argparse.ArgumentParser(description="Multi-Floor 3D FPV Autopilot (Penrose / Atrium 5-Floor GLB)")
    parser.add_argument("--world", choices=list(WORLD_CONFIGS.keys()), default="penrose")
    parser.add_argument("--delivery", default=None)
    parser.add_argument("--home", default="H1")
    parser.add_argument("--auto-start", action="store_true", help="Tự động bay ngay không cần bấm Start trên Web")
    args = parser.parse_args()

    wcfg = WORLD_CONFIGS[args.world]
    HOME_PADS = wcfg["homes"]
    DELIVERY_PADS = wcfg["deliveries"]
    ACTIVE_GZ_WORLD = wcfg["gz_world"]
    ACTIVE_WORLD_TITLE = wcfg["title"]
    ACTIVE_FLOOR_H = float(wcfg["floor_height"])
    ACTIVE_MAX_FLOOR = int(wcfg["max_floor"])
    ACTIVE_ATRIUM_CLAMP_X = float(wcfg["atrium_clamp_x"])

    default_delivery = args.delivery or next(iter(DELIVERY_PADS.keys()))
    pilot = PenroseMultiFloorAutopilot(delivery_key=default_delivery, home_key=args.home, auto_start=args.auto_start)
    web = MultiFloorWebServer(host="0.0.0.0", port=8000)
    web.start()

    print(f"[Autopilot-3D] Map: {ACTIVE_WORLD_TITLE} (Tầng 1 -> Tầng {ACTIVE_MAX_FLOOR})")
    print("[Autopilot-3D] Mở trình duyệt chọn tầng giao & điểm về tại: http://localhost:8000")

    try:
        while True:
            while True:
                cmd = web.pop_command()
                if cmd is None:
                    break
                pilot.handle_web_command(cmd)
                print(f"[Autopilot-3D][Web] {cmd} -> state={pilot.state}")

            pilot.step()
            frame = pilot.render_monitor_frame()
            web.update(
                frame,
                {
                    "world": ACTIVE_WORLD_TITLE,
                    "state": pilot.state,
                    "note": pilot.status_note,
                    "delivery": pilot.delivery.label,
                    "home": pilot.home.label,
                    "current_floor": max(1, min(ACTIVE_MAX_FLOOR, int(pilot.pos[2] / ACTIVE_FLOOR_H) + 1)),
                    "pos_m": {"x": round(pilot.pos[0], 2), "y": round(pilot.pos[1], 2), "z": round(pilot.pos[2], 2)},
                    "fpv_cam_ok": pilot.fpv_received,
                    "aruco_detected": pilot.last_aruco is not None,
                },
            )
            time.sleep(0.05)
    except KeyboardInterrupt:
        print("\n[Penrose-3D] Dừng drone an toàn...")
        pilot._send_body_vel(0, 0, 0, 0)
    finally:
        web.stop()


if __name__ == "__main__":
    main()
