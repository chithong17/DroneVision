"""Interface chung cho mọi nguồn camera (Webcam, IP Cam, Raspberry Pi Camera)."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Optional

import numpy as np


@dataclass
class FramePacket:
    frame: np.ndarray
    timestamp: float
    frame_id: int
    width: int
    height: int


class CameraSource(ABC):
    @abstractmethod
    def open(self) -> None:
        """Khởi tạo và mở kết nối tới camera."""

    @abstractmethod
    def read(self) -> Optional[FramePacket]:
        """Đọc khung hình mới nhất (BGR numpy array). Trả None nếu chưa có ảnh."""

    @abstractmethod
    def close(self) -> None:
        """Giải phóng tài nguyên camera."""

    def __enter__(self) -> "CameraSource":
        self.open()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        self.close()
