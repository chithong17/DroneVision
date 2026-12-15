"""Nguồn camera Raspberry Pi CSI (Picamera2) - chỉ dùng trên Raspberry Pi OS."""

from __future__ import annotations

import time
from typing import Optional

import cv2

from src.camera.base import CameraSource, FramePacket
from src.config_loader import CameraConfig


class PiCamera2Source(CameraSource):
    """Wrapper cho thư viện picamera2 trên Raspberry Pi."""

    def __init__(self, config: CameraConfig) -> None:
        self._cfg = config
        self._picam2 = None
        self._frame_id = 0

    def open(self) -> None:
        try:
            from picamera2 import Picamera2  # type: ignore
        except ImportError as exc:
            raise RuntimeError(
                "Không tìm thấy thư viện 'picamera2'. "
                "Thư viện này chỉ có trên Raspberry Pi OS (cài qua: sudo apt install python3-picamera2). "
                "Nếu đang chạy trên Laptop hoặc dùng USB webcam, hãy đặt camera.backend: opencv."
            ) from exc

        picam2 = Picamera2()
        video_cfg = picam2.create_video_configuration(
            main={"size": (self._cfg.width, self._cfg.height), "format": "RGB888"},
            controls={"FrameRate": self._cfg.fps},
        )
        picam2.configure(video_cfg)
        picam2.start()
        time.sleep(0.5)
        self._picam2 = picam2

    def read(self) -> Optional[FramePacket]:
        if self._picam2 is None:
            return None
        frame = self._picam2.capture_array()
        # Picamera2 format RGB888 thực tế trả về thứ tự BGR tương thích OpenCV trên hầu hết bản mới,
        # nhưng vẫn hỗ trợ lật ảnh theo cấu hình.
        if self._cfg.flip_horizontal and self._cfg.flip_vertical:
            frame = cv2.flip(frame, -1)
        elif self._cfg.flip_horizontal:
            frame = cv2.flip(frame, 1)
        elif self._cfg.flip_vertical:
            frame = cv2.flip(frame, 0)

        self._frame_id += 1
        h, w = frame.shape[:2]
        return FramePacket(
            frame=frame,
            timestamp=time.monotonic(),
            frame_id=self._frame_id,
            width=w,
            height=h,
        )

    def close(self) -> None:
        if self._picam2 is not None:
            self._picam2.stop()
            self._picam2.close()
            self._picam2 = None


def create_camera(config: CameraConfig) -> CameraSource:
    """Factory tạo đúng loại camera theo file cấu hình."""
    backend = config.backend.lower().strip()
    if backend == "opencv":
        from src.camera.opencv_cam import OpenCVCamera

        return OpenCVCamera(config)
    if backend == "picam2":
        return PiCamera2Source(config)
    raise ValueError(f"Camera backend không hợp lệ: {config.backend!r} (chỉ hỗ trợ 'opencv' hoặc 'picam2')")
