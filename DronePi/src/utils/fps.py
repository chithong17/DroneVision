"""Đo FPS và thời gian xử lý trung bình (EMA) cho từng bước."""

from __future__ import annotations

import time


class FpsMeter:
    def __init__(self, alpha: float = 0.2) -> None:
        self._alpha = alpha
        self._last_ts: float | None = None
        self.fps: float = 0.0
        self.loop_ms: float = 0.0

    def tick(self) -> float:
        now = time.monotonic()
        if self._last_ts is not None:
            dt = max(now - self._last_ts, 1e-6)
            inst_fps = 1.0 / dt
            inst_ms = dt * 1000.0
            if self.fps <= 0.0:
                self.fps = inst_fps
                self.loop_ms = inst_ms
            else:
                self.fps = (1.0 - self._alpha) * self.fps + self._alpha * inst_fps
                self.loop_ms = (1.0 - self._alpha) * self.loop_ms + self._alpha * inst_ms
        self._last_ts = now
        return self.fps
