"""Máy trạng thái nhiệm vụ giao hàng (Mission State Machine) có Failsafe an toàn."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Optional

from src.config_loader import NavigationConfig
from src.navigation.guidance import (
    FLAG_HEARTBEAT,
    FLAG_RELEASE_PAYLOAD,
    FLAG_REQUEST_LAND,
    ControlCommand,
    GuidanceController,
)
from src.vision.aruco_tracker import ArucoDetection
from src.vision.obstacle_zone import ObstacleAdvice


class MissionState(str, Enum):
    IDLE = "IDLE"
    SEARCH = "SEARCH"
    APPROACH = "APPROACH"
    ALIGN = "ALIGN"
    DESCEND = "DESCEND"
    DROP = "DROP"
    RTL = "RTL"
    DONE = "DONE"
    FAILSAFE = "FAILSAFE"


@dataclass
class MissionStepOutput:
    state: MissionState
    command: ControlCommand
    status_note: str
    target_marker_id: int


class DeliveryStateMachine:
    """Quản lý trọn chu trình: IDLE -> SEARCH -> APPROACH -> ALIGN -> DESCEND -> DROP -> RTL -> DONE."""

    def __init__(
        self,
        config: NavigationConfig,
        delivery_marker_id: int = 0,
        home_marker_id: int = 1,
    ) -> None:
        self._cfg = config
        self._delivery_id = delivery_marker_id
        self._home_id = home_marker_id
        self._guidance = GuidanceController(config)

        self.state: MissionState = (
            MissionState.SEARCH if config.auto_start_mission else MissionState.IDLE
        )
        self._align_start_ts: Optional[float] = None
        self._drop_start_ts: Optional[float] = None
        self._last_seen_ts: Optional[float] = None
        self.payload_dropped: bool = False

    @property
    def active_target_marker_id(self) -> int:
        if self.state == MissionState.RTL:
            return self._home_id
        return self._delivery_id

    def start_mission(self) -> None:
        self._guidance.reset()
        self.payload_dropped = False
        self._align_start_ts = None
        self._drop_start_ts = None
        self._last_seen_ts = None
        self.state = MissionState.SEARCH

    def trigger_failsafe(self, reason: str = "Manual failsafe") -> MissionStepOutput:
        self._guidance.reset()
        self.state = MissionState.FAILSAFE
        return MissionStepOutput(
            state=self.state,
            command=ControlCommand(flags=FLAG_HEARTBEAT, hint_text="FAILSAFE HOVER"),
            status_note=reason,
            target_marker_id=self.active_target_marker_id,
        )

    def reset_to_idle(self) -> None:
        self._guidance.reset()
        self._align_start_ts = None
        self._drop_start_ts = None
        self._last_seen_ts = None
        self.payload_dropped = False
        self.state = MissionState.IDLE

    def step(
        self,
        now_ts: float,
        target: Optional[ArucoDetection],
        obstacle: Optional[ObstacleAdvice] = None,
    ) -> MissionStepOutput:
        # 1. Kiểm tra an toàn người/vật cản ở mức ưu tiên cao nhất
        if obstacle is not None and self.state not in (MissionState.IDLE, MissionState.DONE):
            if obstacle.action == "STOP_PERSON":
                self._align_start_ts = None
                self._guidance.reset()
                return MissionStepOutput(
                    state=self.state,
                    command=ControlCommand(flags=FLAG_HEARTBEAT, hint_text="DUNG - CO NGUOI"),
                    status_note=obstacle.reason,
                    target_marker_id=self.active_target_marker_id,
                )
            if obstacle.action in ("SHIFT_LEFT", "SHIFT_RIGHT") and self.state in (
                MissionState.SEARCH,
                MissionState.APPROACH,
            ):
                vy = -0.25 if obstacle.action == "SHIFT_LEFT" else 0.25
                return MissionStepOutput(
                    state=self.state,
                    command=ControlCommand(
                        vy=vy,
                        flags=FLAG_HEARTBEAT,
                        hint_text="NE TRAI" if vy < 0 else "NE PHAI",
                    ),
                    status_note=obstacle.reason,
                    target_marker_id=self.active_target_marker_id,
                )
            if obstacle.action == "STOP_BLOCKED":
                self._guidance.reset()
                return MissionStepOutput(
                    state=self.state,
                    command=ControlCommand(flags=FLAG_HEARTBEAT, hint_text="DUNG - VAT CAN"),
                    status_note=obstacle.reason,
                    target_marker_id=self.active_target_marker_id,
                )

        # 2. Xử lý từng trạng thái
        if self.state == MissionState.IDLE:
            return MissionStepOutput(
                state=self.state,
                command=ControlCommand(flags=FLAG_HEARTBEAT, hint_text="CHO LENH (NHAN S)"),
                status_note="Đang chờ bắt đầu nhiệm vụ (nhấn 's' để Start)",
                target_marker_id=self.active_target_marker_id,
            )

        if self.state == MissionState.DONE:
            return MissionStepOutput(
                state=self.state,
                command=ControlCommand(flags=FLAG_HEARTBEAT | FLAG_REQUEST_LAND, hint_text="HOAN THANH"),
                status_note="Hoàn thành nhiệm vụ giao hàng (nhấn 'r' để chạy lại)",
                target_marker_id=self.active_target_marker_id,
            )

        if self.state == MissionState.FAILSAFE:
            return MissionStepOutput(
                state=self.state,
                command=ControlCommand(flags=FLAG_HEARTBEAT, hint_text="FAILSAFE"),
                status_note="Đang ở chế độ an toàn FAILSAFE (nhấn 'r' để reset)",
                target_marker_id=self.active_target_marker_id,
            )

        if self.state == MissionState.DROP:
            if self._drop_start_ts is None:
                self._drop_start_ts = now_ts
            elapsed = now_ts - self._drop_start_ts
            if elapsed >= self._cfg.drop_hold_sec:
                self.payload_dropped = True
                self._drop_start_ts = None
                self._last_seen_ts = None
                self._guidance.reset()
                self.state = MissionState.RTL
                return MissionStepOutput(
                    state=self.state,
                    command=ControlCommand(vz=0.2, flags=FLAG_HEARTBEAT, hint_text="DA THA -> VE HOME"),
                    status_note="Đã thả hàng -> Chuyển sang tìm mã Home (ID 1) quay về",
                    target_marker_id=self.active_target_marker_id,
                )
            return MissionStepOutput(
                state=self.state,
                command=ControlCommand(
                    flags=FLAG_HEARTBEAT | FLAG_RELEASE_PAYLOAD,
                    hint_text=f"DANG THA HANG ({elapsed:.1f}s)",
                ),
                status_note=f"Đang mở chốt thả hàng ({elapsed:.1f}/{self._cfg.drop_hold_sec:.1f}s)",
                target_marker_id=self.active_target_marker_id,
            )

        # Các trạng thái cần nhìn thấy ArUco: SEARCH, APPROACH, ALIGN, DESCEND, RTL
        if target is None:
            if self.state in (MissionState.SEARCH, MissionState.RTL):
                self._guidance.reset()
                label = "Home (ID 1)" if self.state == MissionState.RTL else f"bãi đáp (ID {self._delivery_id})"
                return MissionStepOutput(
                    state=self.state,
                    command=ControlCommand(flags=FLAG_HEARTBEAT, hint_text="DANG TIM BAI DAP"),
                    status_note=f"Đang tìm {label}...",
                    target_marker_id=self.active_target_marker_id,
                )

            # Đang APPROACH / ALIGN / DESCEND nhưng bị mất marker
            if self._last_seen_ts is not None and (now_ts - self._last_seen_ts) > self._cfg.target_lost_timeout_sec:
                self._align_start_ts = None
                self._guidance.reset()
                self.state = MissionState.SEARCH
                return MissionStepOutput(
                    state=self.state,
                    command=ControlCommand(flags=FLAG_HEARTBEAT, hint_text="MAT MUC TIEU -> TIM LAI"),
                    status_note="Mất bãi đáp quá thời gian -> Quay lại SEARCH",
                    target_marker_id=self.active_target_marker_id,
                )

            return MissionStepOutput(
                state=self.state,
                command=ControlCommand(flags=FLAG_HEARTBEAT, hint_text="MAT TAM THOI - HOVER"),
                status_note="Tạm mất marker -> Giữ vị trí chờ thấy lại",
                target_marker_id=self.active_target_marker_id,
            )

        # Đã thấy target ArUco
        self._last_seen_ts = now_ts
        centered = self._guidance.is_centered(target.error_x, target.error_y, target.yaw_deg)

        if self.state == MissionState.SEARCH:
            self.state = MissionState.APPROACH

        if self.state == MissionState.APPROACH:
            cmd = self._guidance.compute_align(target.error_x, target.error_y, target.yaw_deg)
            if centered:
                self._align_start_ts = now_ts
                self.state = MissionState.ALIGN
                return MissionStepOutput(
                    state=self.state,
                    command=cmd,
                    status_note="Đã vào vùng tâm -> Chuyển sang ALIGN giữ ổn định",
                    target_marker_id=self.active_target_marker_id,
                )
            return MissionStepOutput(
                state=self.state,
                command=cmd,
                status_note=f"Đang tiếp cận bãi đáp ID {target.marker_id} (d≈{target.distance_m:.2f}m)",
                target_marker_id=self.active_target_marker_id,
            )

        if self.state == MissionState.ALIGN:
            cmd = self._guidance.compute_align(target.error_x, target.error_y, target.yaw_deg)
            if not centered:
                self._align_start_ts = None
                self.state = MissionState.APPROACH
                return MissionStepOutput(
                    state=self.state,
                    command=cmd,
                    status_note="Bị lệch khỏi tâm -> Quay lại APPROACH",
                    target_marker_id=self.active_target_marker_id,
                )
            if self._align_start_ts is None:
                self._align_start_ts = now_ts
            held = now_ts - self._align_start_ts
            if held >= self._cfg.align_hold_sec:
                self.state = MissionState.DESCEND
                descend_cmd = self._guidance.compute_align(
                    target.error_x,
                    target.error_y,
                    target.yaw_deg,
                    descend_rate=-0.25,
                    flags=FLAG_HEARTBEAT | FLAG_REQUEST_LAND,
                )
                return MissionStepOutput(
                    state=self.state,
                    command=descend_cmd,
                    status_note="Căn tâm ổn định -> Bắt đầu hạ độ cao DESCEND",
                    target_marker_id=self.active_target_marker_id,
                )
            return MissionStepOutput(
                state=self.state,
                command=cmd,
                status_note=f"Đang giữ tâm ({held:.1f}/{self._cfg.align_hold_sec:.1f}s)",
                target_marker_id=self.active_target_marker_id,
            )

        if self.state == MissionState.DESCEND:
            cmd = self._guidance.compute_align(
                target.error_x,
                target.error_y,
                target.yaw_deg,
                descend_rate=-0.25,
                flags=FLAG_HEARTBEAT | FLAG_REQUEST_LAND,
            )
            if target.distance_m <= self._cfg.descend_target_dist_m:
                self._drop_start_ts = now_ts
                self.state = MissionState.DROP
                return MissionStepOutput(
                    state=self.state,
                    command=ControlCommand(
                        flags=FLAG_HEARTBEAT | FLAG_RELEASE_PAYLOAD,
                        hint_text="DEN DO CAO -> THA HANG",
                    ),
                    status_note=f"Đạt độ cao thả hàng (d={target.distance_m:.2f}m) -> DROP",
                    target_marker_id=self.active_target_marker_id,
                )
            return MissionStepOutput(
                state=self.state,
                command=cmd,
                status_note=f"Đang hạ độ cao (cách bãi đáp ≈ {target.distance_m:.2f}m)",
                target_marker_id=self.active_target_marker_id,
            )

        if self.state == MissionState.RTL:
            cmd = self._guidance.compute_align(
                target.error_x,
                target.error_y,
                target.yaw_deg,
                descend_rate=-0.20 if centered else 0.0,
                flags=FLAG_HEARTBEAT | (FLAG_REQUEST_LAND if centered else 0),
            )
            if centered and target.distance_m <= self._cfg.descend_target_dist_m:
                self.state = MissionState.DONE
                return MissionStepOutput(
                    state=self.state,
                    command=ControlCommand(flags=FLAG_HEARTBEAT | FLAG_REQUEST_LAND, hint_text="DA VE HOME"),
                    status_note="Đã hạ cánh tại Home -> Hoàn thành nhiệm vụ",
                    target_marker_id=self.active_target_marker_id,
                )
            return MissionStepOutput(
                state=self.state,
                command=cmd,
                status_note=f"Đang căn tâm về Home ID {self._home_id} (d≈{target.distance_m:.2f}m)",
                target_marker_id=self.active_target_marker_id,
            )

        return self.trigger_failsafe("Trạng thái không xác định")
