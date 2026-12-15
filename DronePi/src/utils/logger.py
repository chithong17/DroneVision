"""Ghi log dữ liệu telemetry/vision/navigation ra file CSV để phân tích và làm báo cáo."""

from __future__ import annotations

import csv
import time
from datetime import datetime
from pathlib import Path
from typing import Any

from src.config_loader import PROJECT_ROOT


class CsvFlightLogger:
    HEADERS = [
        "ts_mono",
        "fps",
        "state",
        "aruco_detected",
        "aruco_id",
        "aruco_ex",
        "aruco_ey",
        "aruco_yaw_deg",
        "aruco_dist_m",
        "obstacle_action",
        "num_detections",
        "cmd_vx",
        "cmd_vy",
        "cmd_vz",
        "cmd_yaw_rate",
        "cmd_flags",
        "mock_alt_m",
    ]

    def __init__(self, enabled: bool, log_dir: str | Path) -> None:
        self.enabled = enabled
        self._file = None
        self._writer = None
        self.path: Path | None = None

        if not enabled:
            return

        target_dir = Path(log_dir)
        if not target_dir.is_absolute():
            target_dir = PROJECT_ROOT / target_dir
        target_dir.mkdir(parents=True, exist_ok=True)

        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        self.path = target_dir / f"dronepi_{stamp}.csv"
        self._file = self.path.open("w", newline="", encoding="utf-8")
        self._writer = csv.writer(self._file)
        self._writer.writerow(self.HEADERS)

    def write(self, row: dict[str, Any]) -> None:
        if not self.enabled or self._writer is None:
            return
        values = [row.get(col, "") for col in self.HEADERS]
        if values[0] == "":
            values[0] = f"{time.monotonic():.4f}"
        self._writer.writerow(values)

    def close(self) -> None:
        if self._file is not None:
            self._file.flush()
            self._file.close()
            self._file = None
            self._writer = None
