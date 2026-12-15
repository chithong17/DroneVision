"""AI Monocular Depth (Intel MiDaS v2.1 Small ONNX) + VFH+ 24-bin cho DronePi (Laptop & Raspberry Pi)."""

from __future__ import annotations

import math
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional, Tuple

import cv2
import numpy as np

from src.config_loader import PROJECT_ROOT, DepthConfig


@dataclass
class DepthVfhResult:
    action: str                      # CLEAR | SHIFT_LEFT | SHIFT_RIGHT | STOP_BLOCKED
    steer_deg: float                 # Góc lái đề xuất (+ = Trái, - = Phải)
    densities: np.ndarray            # 24 bin [0..1]
    blocked: np.ndarray              # 24 bin bool
    chosen_bin: Optional[int]
    boxes: List[Tuple[int, int, int, int]]
    depth_vis: Optional[np.ndarray]  # Bản đồ nhiệt INFERNO (256x256 BGR)
    max_inv_depth: float


class MidasDepthVfhPlanner:
    """Ước lượng chiều sâu 3D từ 1 camera RGB (MiDaS ONNX) và lập kế hoạch tránh vật cản VFH+ 24-bin."""

    def __init__(self, config: DepthConfig) -> None:
        self._cfg = config
        self._sess = None
        self._input_name = ""
        self._available = False
        self.status_message = "AI Depth tắt trong config"
        self._frame_counter = 0
        self._cached: Optional[DepthVfhResult] = None

        self._num_bins = max(8, int(config.num_bins))
        self._bin_blocked = np.zeros(self._num_bins, dtype=bool)
        self._prev_steer_deg: Optional[float] = None
        half_fov_deg = config.hfov_deg / 2.0
        self._bin_angles_deg = np.linspace(half_fov_deg, -half_fov_deg, self._num_bins)
        self._mean = np.array([0.485, 0.456, 0.406], dtype=np.float32)
        self._std = np.array([0.229, 0.224, 0.225], dtype=np.float32)

        if not config.enabled:
            return

        try:
            import onnxruntime as ort  # type: ignore
        except ImportError:
            self.status_message = "Chưa cài 'onnxruntime'. Chạy pip install onnxruntime để bật AI Depth."
            return

        model_path = Path(config.model_path)
        if not model_path.is_absolute():
            model_path = PROJECT_ROOT / model_path
        if not model_path.exists():
            self.status_message = f"Không tìm thấy model Depth: {model_path}"
            return

        so = ort.SessionOptions()
        so.intra_op_num_threads = 4
        self._sess = ort.InferenceSession(str(model_path), sess_options=so, providers=["CPUExecutionProvider"])
        self._input_name = self._sess.get_inputs()[0].name
        self._available = True
        self.status_message = f"AI Depth sẵn sàng ({model_path.name}, VFH+ {self._num_bins}-bin)"

    @property
    def is_available(self) -> bool:
        return self._available

    @property
    def is_enabled(self) -> bool:
        return bool(self._cfg.enabled and self._available)

    def reset(self) -> None:
        self._bin_blocked[:] = False
        self._prev_steer_deg = None
        self._cached = None

    def _predict_inv_depth(self, bgr: np.ndarray) -> np.ndarray:
        rgb = cv2.resize(cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB), (256, 256), interpolation=cv2.INTER_AREA)
        inp = (rgb.astype(np.float32) / 255.0 - self._mean) / self._std
        blob = np.transpose(inp, (2, 0, 1))[None, ...]
        out = self._sess.run(None, {self._input_name: blob})[0]
        return np.squeeze(out).astype(np.float32)

    def analyze(self, frame: np.ndarray) -> Optional[DepthVfhResult]:
        if not self.is_enabled or self._sess is None:
            return None

        self._frame_counter += 1
        step = max(1, int(self._cfg.run_every_n_frames))
        if (self._frame_counter - 1) % step != 0 and self._cached is not None:
            return self._cached

        h, w = frame.shape[:2]
        y1_frac, y2_frac = 0.18, 0.78
        y1, y2 = int(h * y1_frac), int(h * y2_frac)

        inv_depth = self._predict_inv_depth(frame)
        dh, dw = inv_depth.shape
        dy1, dy2 = int(dh * y1_frac), int(dh * y2_frac)
        roi_d = inv_depth[dy1:dy2, :]

        # Ngưỡng thích nghi cho cả camera thật lẫn mô phỏng:
        # Vật cản gần vừa phải vượt ngưỡng tuyệt đối, vừa nổi bật hơn nền xa (percentile 20)
        p20 = float(np.percentile(roi_d, 20))
        close_thresh = max(float(self._cfg.close_threshold), p20 + 210.0)
        max_inv = float(np.max(roi_d))

        near_mask = (roi_d >= close_thresh).astype(np.uint8) * 255
        near_mask = cv2.morphologyEx(near_mask, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
        near_mask = cv2.morphologyEx(near_mask, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))

        contours, _ = cv2.findContours(near_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        boxes: List[Tuple[int, int, int, int]] = []
        sx = w / float(dw)
        sy = (y2 - y1) / float(max(dy2 - dy1, 1))
        min_area = int(dw * (dy2 - dy1) * 0.015)
        for cnt in contours:
            if cv2.contourArea(cnt) < min_area:
                continue
            bx, by, bw, bh = cv2.boundingRect(cnt)
            boxes.append((int(bx * sx), int(by * sy + y1), int((bx + bw) * sx), int((by + bh) * sy + y1)))

        d_min = float(np.percentile(inv_depth, 5))
        d_max = max(d_min + 250.0, float(np.percentile(inv_depth, 98)))
        d_norm = np.clip((inv_depth - d_min) / (d_max - d_min), 0.0, 1.0)
        depth_vis = cv2.applyColorMap((d_norm * 255).astype(np.uint8), cv2.COLORMAP_INFERNO)

        # Polar Histogram 24-bin
        densities = np.zeros(self._num_bins, dtype=np.float32)
        bin_w = dw / float(self._num_bins)
        for i in range(self._num_bins):
            xs = int(round(i * bin_w))
            xe = max(xs + 1, int(round((i + 1) * bin_w)))
            col_m = near_mask[:, xs:xe]
            col_d = roi_d[:, xs:xe]
            occ = float(np.count_nonzero(col_m)) / float(max(col_m.size, 1))
            p90 = float(np.percentile(col_d, 90))
            boost = min(1.0, (p90 - close_thresh) / 260.0) if p90 > close_thresh else 0.0
            densities[i] = max(occ, boost * 0.75)

        smooth = densities.copy()
        if self._num_bins >= 3:
            smooth[1:-1] = 0.2 * densities[:-2] + 0.6 * densities[1:-1] + 0.2 * densities[2:]

        for i in range(self._num_bins):
            if self._bin_blocked[i]:
                if smooth[i] < self._cfg.tau_low:
                    self._bin_blocked[i] = False
            else:
                if smooth[i] > self._cfg.tau_high:
                    self._bin_blocked[i] = True

        inflated = self._bin_blocked.copy()
        inf_b = int(self._cfg.inflate_bins)
        for i in range(self._num_bins):
            if self._bin_blocked[i]:
                inflated[max(0, i - inf_b) : min(self._num_bins, i + inf_b + 1)] = True

        # Narrow Valley Filter (< min_gap_bins)
        min_gap = max(2, int(self._cfg.min_gap_bins))
        navigable = np.zeros(self._num_bins, dtype=bool)
        idx = 0
        while idx < self._num_bins:
            if inflated[idx]:
                idx += 1
                continue
            start = idx
            while idx < self._num_bins and not inflated[idx]:
                idx += 1
            if (idx - start) >= min_gap:
                navigable[start:idx] = True
        inflated = ~navigable

        mid_lo = self._num_bins // 2 - 2
        mid_hi = self._num_bins // 2 + 2
        center_clear = not bool(np.any(inflated[mid_lo:mid_hi]))

        best_bin: Optional[int] = None
        best_cost = float("inf")
        for i in range(self._num_bins):
            if inflated[i]:
                continue
            ang = float(self._bin_angles_deg[i])
            d_prev = abs(ang - self._prev_steer_deg) if self._prev_steer_deg is not None else 0.0
            near_wall = (i > 0 and inflated[i - 1]) or (i < self._num_bins - 1 and inflated[i + 1])
            cost = 1.6 * abs(ang) + 2.2 * d_prev + (12.0 if near_wall else 0.0)
            if cost < best_cost:
                best_cost = cost
                best_bin = i

        if best_bin is None:
            res = DepthVfhResult("STOP_BLOCKED", 0.0, smooth, inflated, None, boxes, depth_vis, max_inv)
        elif center_clear:
            self._prev_steer_deg = 0.0
            res = DepthVfhResult("CLEAR", 0.0, smooth, inflated, self._num_bins // 2, boxes, depth_vis, max_inv)
        else:
            steer_deg = float(self._bin_angles_deg[best_bin])
            self._prev_steer_deg = steer_deg
            action = "SHIFT_LEFT" if steer_deg > 0 else "SHIFT_RIGHT"
            res = DepthVfhResult(action, steer_deg, smooth, inflated, best_bin, boxes, depth_vis, max_inv)

        self._cached = res
        return res
