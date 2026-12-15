"""Unit test cho AI Depth + VFH+ 24-bin (MidasDepthVfhPlanner) trong DronePi."""

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.config_loader import DepthConfig
from src.vision.depth_vfh import MidasDepthVfhPlanner


def test_midas_depth_vfh_runs_on_frame():
    cfg = DepthConfig(enabled=True, model_path="models/midas_v21_small_256.onnx", run_every_n_frames=1)
    planner = MidasDepthVfhPlanner(cfg)
    assert planner.is_available is True

    frame = np.full((480, 640, 3), 140, dtype=np.uint8)
    res = planner.analyze(frame)
    assert res is not None
    assert res.action in ("CLEAR", "SHIFT_LEFT", "SHIFT_RIGHT", "STOP_BLOCKED")
    assert len(res.densities) == 24
    assert len(res.blocked) == 24
    assert res.depth_vis is not None and res.depth_vis.shape == (256, 256, 3)
