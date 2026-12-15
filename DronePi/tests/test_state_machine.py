"""Unit tests cho DeliveryStateMachine và các tình huống an toàn (Failsafe / Person stop)."""

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.config_loader import NavigationConfig
from src.navigation.guidance import FLAG_RELEASE_PAYLOAD
from src.navigation.state_machine import DeliveryStateMachine, MissionState
from src.vision.aruco_tracker import ArucoDetection
from src.vision.obstacle_zone import ObstacleAdvice


def _make_marker(marker_id: int, ex: float = 0.0, ey: float = 0.0, dist_m: float = 1.2) -> ArucoDetection:
    return ArucoDetection(
        marker_id=marker_id,
        corners=np.zeros((4, 2), dtype=np.float32),
        center_px=(320.0, 240.0),
        error_x=ex,
        error_y=ey,
        yaw_deg=0.0,
        size_px=80.0,
        distance_m=dist_m,
    )


def test_full_delivery_cycle_and_rtl():
    cfg = NavigationConfig(
        auto_start_mission=True,
        align_hold_sec=1.0,
        descend_target_dist_m=0.45,
        drop_hold_sec=1.5,
    )
    sm = DeliveryStateMachine(cfg, delivery_marker_id=0, home_marker_id=1)
    assert sm.state == MissionState.SEARCH

    # 1. Thấy bãi đáp lệch tâm -> APPROACH
    out = sm.step(1.0, _make_marker(0, ex=0.4, ey=0.0, dist_m=1.5))
    assert out.state == MissionState.APPROACH

    # 2. Vào đúng tâm -> ALIGN
    out = sm.step(2.0, _make_marker(0, ex=0.0, ey=0.0, dist_m=1.2))
    assert out.state == MissionState.ALIGN

    # 3. Giữ tâm đủ 1.0s -> DESCEND
    out = sm.step(3.1, _make_marker(0, ex=0.0, ey=0.0, dist_m=1.0))
    assert out.state == MissionState.DESCEND
    assert out.command.vz < 0.0

    # 4. Hạ đến khoảng cách <= 0.45m -> DROP (bật cờ thả hàng)
    out = sm.step(4.0, _make_marker(0, ex=0.0, ey=0.0, dist_m=0.40))
    assert out.state == MissionState.DROP
    assert (out.command.flags & FLAG_RELEASE_PAYLOAD) != 0

    # 5. Giữ thả hàng đủ 1.5s -> RTL (tìm Home ID 1)
    out = sm.step(5.6, None)
    assert out.state == MissionState.RTL
    assert sm.active_target_marker_id == 1
    assert sm.payload_dropped is True

    # 6. Thấy Home ID 1 ở đúng tâm và độ cao thấp -> DONE
    out = sm.step(7.0, _make_marker(1, ex=0.0, ey=0.0, dist_m=0.40))
    assert out.state == MissionState.DONE


def test_person_in_center_stops_descent_immediately():
    cfg = NavigationConfig(auto_start_mission=True, align_hold_sec=0.5)
    sm = DeliveryStateMachine(cfg)

    sm.step(1.0, _make_marker(0, ex=0.0, ey=0.0, dist_m=1.0))  # -> ALIGN
    sm.step(1.6, _make_marker(0, ex=0.0, ey=0.0, dist_m=1.0))  # -> DESCEND
    assert sm.state == MissionState.DESCEND

    person_warning = ObstacleAdvice(
        action="STOP_PERSON",
        person_detected=True,
        left_load=0.0,
        center_load=0.25,
        right_load=0.0,
        reason="Có người dưới bãi đáp",
    )
    out = sm.step(2.0, _make_marker(0, ex=0.0, ey=0.0, dist_m=0.8), obstacle=person_warning)
    assert out.command.vx == 0.0
    assert out.command.vy == 0.0
    assert out.command.vz == 0.0
    assert "NGUOI" in out.command.hint_text


def test_target_lost_returns_to_search_after_timeout():
    cfg = NavigationConfig(auto_start_mission=True, target_lost_timeout_sec=2.0)
    sm = DeliveryStateMachine(cfg)

    sm.step(1.0, _make_marker(0, ex=0.3, ey=0.2))
    assert sm.state == MissionState.APPROACH

    # Mất marker 1s -> vẫn giữ trạng thái chờ
    out = sm.step(2.0, None)
    assert out.state == MissionState.APPROACH

    # Mất marker quá 2s -> quay về SEARCH
    out = sm.step(3.5, None)
    assert out.state == MissionState.SEARCH
