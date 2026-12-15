"""Nguồn camera qua OpenCV: hỗ trợ Webcam laptop, USB cam trên Pi, và IP Webcam điện thoại."""

from __future__ import annotations

import threading
import time
from typing import Optional

import cv2
import numpy as np

from src.camera.base import CameraSource, FramePacket
from src.config_loader import CameraConfig


class OpenCVCamera(CameraSource):
    """Đọc camera ở luồng nền để luôn lấy khung hình mới nhất, tránh trễ buffer."""

    def __init__(self, config: CameraConfig) -> None:
        self._cfg = config
        self._cap: Optional[cv2.VideoCapture] = None
        self._lock = threading.Lock()
        self._latest_frame: Optional[np.ndarray] = None
        self._latest_ts: float = 0.0
        self._frame_id: int = 0
        self._running = False
        self._thread: Optional[threading.Thread] = None

    def open(self) -> None:
        source = self._cfg.source
        if isinstance(source, int):
            # Trên Windows dùng CAP_DSHOW giúp mở webcam nhanh và ổn định hơn
            cap = cv2.VideoCapture(source, cv2.CAP_DSHOW)
            if not cap.isOpened():
                cap.release()
                cap = cv2.VideoCapture(source)
        else:
            cap = cv2.VideoCapture(str(source))

        if not cap.isOpened():
            raise RuntimeError(
                f"Không thể mở camera (source={source!r}). "
                "Kiểm tra lại webcam, quyền camera Windows hoặc URL IP Webcam."
            )

        cap.set(cv2.CAP_PROP_FRAME_WIDTH, self._cfg.width)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self._cfg.height)
        cap.set(cv2.CAP_PROP_FPS, self._cfg.fps)
        cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)

        self._cap = cap
        self._running = True
        self._thread = threading.Thread(target=self._reader_loop, daemon=True)
        self._thread.start()

    def _reader_loop(self) -> None:
        while self._running and self._cap is not None:
            ok, frame = self._cap.read()
            if not ok or frame is None:
                time.sleep(0.01)
                continue

            if self._cfg.flip_horizontal and self._cfg.flip_vertical:
                frame = cv2.flip(frame, -1)
            elif self._cfg.flip_horizontal:
                frame = cv2.flip(frame, 1)
            elif self._cfg.flip_vertical:
                frame = cv2.flip(frame, 0)

            now = time.monotonic()
            with self._lock:
                self._latest_frame = frame
                self._latest_ts = now
                self._frame_id += 1

    def read(self) -> Optional[FramePacket]:
        with self._lock:
            if self._latest_frame is None:
                return None
            frame = self._latest_frame.copy()
            ts = self._latest_ts
            fid = self._frame_id

        h, w = frame.shape[:2]
        return FramePacket(frame=frame, timestamp=ts, frame_id=fid, width=w, height=h)

    def close(self) -> None:
        self._running = False
        if self._thread is not None:
            self._thread.join(timeout=1.0)
            self._thread = None
        if self._cap is not None:
            self._cap.release()
            self._cap = None
