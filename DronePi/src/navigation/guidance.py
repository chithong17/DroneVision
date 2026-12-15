"""Bộ tính lệnh điều hướng (Guidance) từ sai số hình ảnh sang (vx, vy, vz, yaw_rate)."""

from __future__ import annotations

from dataclasses import dataclass

from src.config_loader import NavigationConfig


@dataclass
class ControlCommand:
    """Lệnh điều hướng chuẩn hóa gửi xuống Flight Controller (ESP32).

    Quy ước trục body:
    - vx > 0: tiến về phía trước (lên trên trong ảnh camera nhìn xuống)
    - vy > 0: dịch sang phải (sang phải trong ảnh camera nhìn xuống)
    - vz > 0: bay lên, vz < 0: hạ xuống
    - yaw_rate > 0: xoay phải (theo chiều kim đồng hồ)
    """

    vx: float = 0.0
    vy: float = 0.0
    vz: float = 0.0
    yaw_rate: float = 0.0
    flags: int = 0
    hint_text: str = "HOVER"


# Cờ hành động gửi kèm trong ControlCommand.flags
FLAG_NONE = 0x00
FLAG_HEARTBEAT = 0x01
FLAG_RELEASE_PAYLOAD = 0x02
FLAG_REQUEST_LAND = 0x04
FLAG_EMERGENCY_STOP = 0x80


def _clamp(value: float, limit: float) -> float:
    return max(-limit, min(limit, value))


class GuidanceController:
    """Tính lệnh mượt từ sai số ArUco (ex, ey, yaw) có deadband và lọc EMA."""

    def __init__(self, config: NavigationConfig) -> None:
        self._cfg = config
        self._vx = 0.0
        self._vy = 0.0
        self._vz = 0.0
        self._yaw = 0.0

    def reset(self) -> None:
        self._vx = 0.0
        self._vy = 0.0
        self._vz = 0.0
        self._yaw = 0.0

    def is_centered(self, error_x: float, error_y: float, yaw_deg: float) -> bool:
        return (
            abs(error_x) <= self._cfg.deadband_xy
            and abs(error_y) <= self._cfg.deadband_xy
            and abs(yaw_deg) <= self._cfg.deadband_yaw_deg
        )

    def compute_align(
        self,
        error_x: float,
        error_y: float,
        yaw_deg: float,
        descend_rate: float = 0.0,
        flags: int = FLAG_HEARTBEAT,
    ) -> ControlCommand:
        # Ảnh nhìn xuống: marker ở trên tâm (error_y < 0) -> drone cần tiến (vx > 0)
        raw_vx = 0.0 if abs(error_y) <= self._cfg.deadband_xy else -self._cfg.kp_xy * error_y
        # Marker ở bên phải tâm (error_x > 0) -> drone cần dịch phải (vy > 0)
        raw_vy = 0.0 if abs(error_x) <= self._cfg.deadband_xy else self._cfg.kp_xy * error_x
        raw_yaw = (
            0.0
            if abs(yaw_deg) <= self._cfg.deadband_yaw_deg
            else self._cfg.kp_yaw * (yaw_deg / 90.0)
        )

        target_vx = _clamp(raw_vx, self._cfg.max_vxy)
        target_vy = _clamp(raw_vy, self._cfg.max_vxy)
        target_vz = _clamp(descend_rate, self._cfg.max_vz)
        target_yaw = _clamp(raw_yaw, self._cfg.max_yaw_rate)

        alpha = max(0.05, min(1.0, self._cfg.smoothing_alpha))
        self._vx = (1.0 - alpha) * self._vx + alpha * target_vx
        self._vy = (1.0 - alpha) * self._vy + alpha * target_vy
        self._vz = (1.0 - alpha) * self._vz + alpha * target_vz
        self._yaw = (1.0 - alpha) * self._yaw + alpha * target_yaw

        hint = self._build_hint(self._vx, self._vy, self._vz, self._yaw)
        return ControlCommand(
            vx=round(self._vx, 3),
            vy=round(self._vy, 3),
            vz=round(self._vz, 3),
            yaw_rate=round(self._yaw, 3),
            flags=flags,
            hint_text=hint,
        )

    def _build_hint(self, vx: float, vy: float, vz: float, yaw: float) -> str:
        parts = []
        if vy > 0.05:
            parts.append("PHAI")
        elif vy < -0.05:
            parts.append("TRAI")
        if vx > 0.05:
            parts.append("TIEN")
        elif vx < -0.05:
            parts.append("LUI")
        if vz < -0.05:
            parts.append("HA CANH")
        elif vz > 0.05:
            parts.append("BAY LEN")
        if abs(yaw) > 0.08:
            parts.append("XOAY PHAI" if yaw > 0 else "XOAY TRAI")
        return " + ".join(parts) if parts else "GIU TAM (LOCKED)"
