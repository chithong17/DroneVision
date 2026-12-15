"""Nhận diện bãi đáp ArUco và tính sai số căn tâm (dx, dy, yaw, khoảng cách)."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import List, Optional, Tuple

import cv2
import numpy as np

from src.config_loader import ArucoConfig


@dataclass
class ArucoDetection:
    marker_id: int
    corners: np.ndarray          # shape (4, 2)
    center_px: Tuple[float, float]
    error_x: float               # [-1, +1], dương = marker nằm bên phải tâm ảnh
    error_y: float               # [-1, +1], dương = marker nằm phía dưới tâm ảnh
    yaw_deg: float               # [-180, +180], góc xoay của marker trên mặt phẳng ảnh
    size_px: float               # chiều dài cạnh trung bình (pixel)
    distance_m: float            # ước lượng khoảng cách (mét)


class ArucoTracker:
    """Phát hiện ArUco tương thích cả OpenCV 4.7+ (ArucoDetector) và bản cũ."""

    def __init__(self, config: ArucoConfig) -> None:
        self._cfg = config
        if not hasattr(cv2, "aruco"):
            raise RuntimeError(
                "OpenCV hiện tại thiếu module 'aruco'. Hãy cài 'opencv-contrib-python'."
            )

        dict_id = getattr(cv2.aruco, config.dictionary, None)
        if dict_id is None:
            raise ValueError(f"Từ điển ArUco không hợp lệ: {config.dictionary!r}")

        self._dictionary = cv2.aruco.getPredefinedDictionary(dict_id)
        if hasattr(cv2.aruco, "ArucoDetector"):
            self._params = cv2.aruco.DetectorParameters()
            self._detector = cv2.aruco.ArucoDetector(self._dictionary, self._params)
        else:
            self._params = cv2.aruco.DetectorParameters_create()
            self._detector = None

    def detect(self, frame: np.ndarray, target_id: Optional[int] = None) -> List[ArucoDetection]:
        if not self._cfg.enabled:
            return []

        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        if self._detector is not None:
            corners_list, ids, _ = self._detector.detectMarkers(gray)
        else:
            corners_list, ids, _ = cv2.aruco.detectMarkers(
                gray, self._dictionary, parameters=self._params
            )

        if ids is None or len(ids) == 0:
            return []

        h, w = frame.shape[:2]
        cx_img = w / 2.0
        cy_img = h / 2.0

        results: List[ArucoDetection] = []
        for marker_corners, raw_id in zip(corners_list, ids.flatten()):
            mid = int(raw_id)
            if target_id is not None and mid != target_id:
                continue

            pts = marker_corners.reshape((4, 2)).astype(np.float32)
            mx = float(np.mean(pts[:, 0]))
            my = float(np.mean(pts[:, 1]))

            # Sai số chuẩn hóa [-1, 1] so với tâm khung hình
            ex = max(-1.0, min(1.0, (mx - cx_img) / max(cx_img, 1.0)))
            ey = max(-1.0, min(1.0, (my - cy_img) / max(cy_img, 1.0)))

            # Vector cạnh trên (góc 0 -> góc 1) để xác định góc yaw
            dx_edge = float(pts[1, 0] - pts[0, 0])
            dy_edge = float(pts[1, 1] - pts[0, 1])
            yaw_deg = math.degrees(math.atan2(dy_edge, dx_edge))

            # Độ dài cạnh trung bình (pixel) -> ước lượng khoảng cách theo pinhole camera
            edges = [
                float(np.linalg.norm(pts[(i + 1) % 4] - pts[i]))
                for i in range(4)
            ]
            size_px = sum(edges) / 4.0
            distance_m = (
                (self._cfg.marker_size_m * self._cfg.focal_length_px) / max(size_px, 1.0)
            )

            results.append(
                ArucoDetection(
                    marker_id=mid,
                    corners=pts,
                    center_px=(mx, my),
                    error_x=ex,
                    error_y=ey,
                    yaw_deg=yaw_deg,
                    size_px=size_px,
                    distance_m=distance_m,
                )
            )

        return results
