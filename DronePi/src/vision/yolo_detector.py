"""AI nhận diện vật thể/vật cản bằng YOLO nhẹ (YOLOv8n/YOLO11n, hỗ trợ ONNX/NCNN)."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional, Tuple

import numpy as np

from src.config_loader import PROJECT_ROOT, YoloConfig


@dataclass
class Detection:
    label: str
    confidence: float
    bbox_xyxy: Tuple[int, int, int, int]  # (x1, y1, x2, y2)
    area_ratio: float                     # Tỉ lệ diện tích box / diện tích khung hình


class YoloDetector:
    """Wrapper gọn nhẹ cho Ultralytics YOLO, chạy theo chu kỳ để tiết kiệm CPU trên Pi."""

    def __init__(self, config: YoloConfig) -> None:
        self._cfg = config
        self._model = None
        self._frame_counter = 0
        self._cached_detections: List[Detection] = []
        self._available = False
        self.status_message = "YOLO tắt trong config"

        if not config.enabled:
            return

        try:
            from ultralytics import YOLO  # type: ignore
        except ImportError:
            self.status_message = (
                "Chưa cài 'ultralytics'. Chạy script cài AI hoặc đặt vision.yolo.enabled: false."
            )
            return

        model_path = Path(config.model_path)
        if not model_path.is_absolute():
            model_path = PROJECT_ROOT / model_path
        model_path.parent.mkdir(parents=True, exist_ok=True)

        # Truyền đường dẫn đầy đủ trong DronePi/models/ để Ultralytics tải thẳng vào ổ D
        self._model = YOLO(str(model_path))
        self._available = True
        self.status_message = f"YOLO sẵn sàng ({model_path.name}, imgsz={config.imgsz})"

    @property
    def is_available(self) -> bool:
        return self._available

    @property
    def is_enabled(self) -> bool:
        return bool(self._cfg.enabled and self._available)

    def set_enabled(self, enabled: bool) -> bool:
        self._cfg.enabled = enabled
        if not enabled:
            self._cached_detections = []
        return self.is_enabled

    def detect(self, frame: np.ndarray) -> List[Detection]:
        if not self._cfg.enabled or not self._available or self._model is None:
            return []

        self._frame_counter += 1
        step = max(1, int(self._cfg.run_every_n_frames))
        if (self._frame_counter - 1) % step != 0:
            return list(self._cached_detections)

        h, w = frame.shape[:2]
        frame_area = max(float(h * w), 1.0)

        results = self._model.predict(
            source=frame,
            imgsz=self._cfg.imgsz,
            conf=self._cfg.conf_threshold,
            iou=self._cfg.iou_threshold,
            device=self._cfg.device,
            verbose=False,
        )

        detections: List[Detection] = []
        if results:
            res = results[0]
            names = res.names or {}
            boxes = res.boxes
            if boxes is not None:
                for box in boxes:
                    x1, y1, x2, y2 = [int(v) for v in box.xyxy[0].tolist()]
                    conf = float(box.conf[0].item())
                    cls_id = int(box.cls[0].item())
                    label = str(names.get(cls_id, cls_id))
                    area = max(0, x2 - x1) * max(0, y2 - y1)
                    detections.append(
                        Detection(
                            label=label,
                            confidence=conf,
                            bbox_xyxy=(x1, y1, x2, y2),
                            area_ratio=area / frame_area,
                        )
                    )

        self._cached_detections = detections
        return list(detections)
