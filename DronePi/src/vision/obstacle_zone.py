"""Phân vùng vật cản (Trái / Giữa / Phải) và kiểm tra an toàn con người từ kết quả YOLO."""

from __future__ import annotations

from dataclasses import dataclass
from typing import List, Set

from src.config_loader import YoloConfig
from src.vision.yolo_detector import Detection


@dataclass
class ObstacleAdvice:
    action: str               # CLEAR | SHIFT_LEFT | SHIFT_RIGHT | STOP_PERSON | STOP_BLOCKED
    person_detected: bool
    left_load: float
    center_load: float
    right_load: float
    reason: str


class ObstacleAnalyzer:
    """Đánh giá mức độ bị chặn của 3 vùng khung hình để đề xuất hướng tránh."""

    def __init__(self, config: YoloConfig) -> None:
        self._obstacle_classes: Set[str] = {c.lower() for c in config.obstacle_classes}
        self._person_classes: Set[str] = {c.lower() for c in config.person_safety_classes}
        self._threshold = float(config.obstacle_area_threshold)

    def analyze(self, detections: List[Detection], frame_width: int) -> ObstacleAdvice:
        left_load = 0.0
        center_load = 0.0
        right_load = 0.0
        person_in_center = False

        w = max(frame_width, 1)
        left_bound = w / 3.0
        right_bound = 2.0 * w / 3.0

        for det in detections:
            label = det.label.lower()
            x1, _, x2, _ = det.bbox_xyxy
            cx = (x1 + x2) / 2.0

            if label in self._person_classes and left_bound <= cx <= right_bound:
                if det.area_ratio >= self._threshold * 0.5:
                    person_in_center = True

            if self._obstacle_classes and label not in self._obstacle_classes:
                continue

            if cx < left_bound:
                left_load += det.area_ratio
            elif cx > right_bound:
                right_load += det.area_ratio
            else:
                center_load += det.area_ratio

        if person_in_center:
            return ObstacleAdvice(
                action="STOP_PERSON",
                person_detected=True,
                left_load=left_load,
                center_load=center_load,
                right_load=right_load,
                reason="Phát hiện người trong vùng hạ cánh/trung tâm -> Tạm dừng an toàn",
            )

        if center_load >= self._threshold:
            if left_load < self._threshold and left_load <= right_load:
                return ObstacleAdvice(
                    action="SHIFT_LEFT",
                    person_detected=False,
                    left_load=left_load,
                    center_load=center_load,
                    right_load=right_load,
                    reason="Vật cản ở giữa -> Đề xuất né sang TRÁI",
                )
            if right_load < self._threshold:
                return ObstacleAdvice(
                    action="SHIFT_RIGHT",
                    person_detected=False,
                    left_load=left_load,
                    center_load=center_load,
                    right_load=right_load,
                    reason="Vật cản ở giữa -> Đề xuất né sang PHẢI",
                )
            return ObstacleAdvice(
                action="STOP_BLOCKED",
                person_detected=False,
                left_load=left_load,
                center_load=center_load,
                right_load=right_load,
                reason="Cả 3 vùng bị chặn -> Dừng giữ vị trí",
            )

        return ObstacleAdvice(
            action="CLEAR",
            person_detected=False,
            left_load=left_load,
            center_load=center_load,
            right_load=right_load,
            reason="Đường thông thoáng",
        )
