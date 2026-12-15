"""Unit tests cho bộ điều khiển dẫn đường GuidanceController."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.config_loader import NavigationConfig
from src.navigation.guidance import GuidanceController


def test_centered_within_deadband_returns_zero_command():
    cfg = NavigationConfig(deadband_xy=0.1, deadband_yaw_deg=5.0, smoothing_alpha=1.0)
    ctrl = GuidanceController(cfg)

    assert ctrl.is_centered(0.05, -0.05, 3.0) is True
    cmd = ctrl.compute_align(0.05, -0.05, 3.0)
    assert cmd.vx == 0.0
    assert cmd.vy == 0.0
    assert cmd.yaw_rate == 0.0
    assert "LOCKED" in cmd.hint_text


def test_marker_right_and_above_commands_right_and_forward():
    cfg = NavigationConfig(kp_xy=1.0, deadband_xy=0.05, max_vxy=0.6, smoothing_alpha=1.0)
    ctrl = GuidanceController(cfg)

    # Marker lệch phải (ex > 0) và lệch lên trên (ey < 0) -> drone tiến (vx > 0) và dịch phải (vy > 0)
    cmd = ctrl.compute_align(error_x=0.4, error_y=-0.3, yaw_deg=0.0)
    assert cmd.vy > 0.0
    assert cmd.vx > 0.0
    assert "PHAI" in cmd.hint_text
    assert "TIEN" in cmd.hint_text


def test_output_clamped_to_max_vxy():
    cfg = NavigationConfig(kp_xy=2.0, max_vxy=0.5, smoothing_alpha=1.0)
    ctrl = GuidanceController(cfg)

    cmd = ctrl.compute_align(error_x=1.0, error_y=-1.0, yaw_deg=90.0)
    assert cmd.vy == 0.5
    assert cmd.vx == 0.5
    assert abs(cmd.yaw_rate) <= cfg.max_yaw_rate
