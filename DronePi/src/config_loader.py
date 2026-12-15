"""Tải và kiểm tra cấu hình YAML cho DronePi."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, List, Union

import yaml

PROJECT_ROOT = Path(__file__).resolve().parent.parent


@dataclass
class CameraConfig:
    backend: str = "opencv"
    source: Union[int, str] = 0
    width: int = 640
    height: int = 480
    fps: int = 30
    flip_horizontal: bool = False
    flip_vertical: bool = False


@dataclass
class ArucoConfig:
    enabled: bool = True
    dictionary: str = "DICT_4X4_50"
    delivery_marker_id: int = 0
    home_marker_id: int = 1
    marker_size_m: float = 0.15
    focal_length_px: float = 620.0


@dataclass
class YoloConfig:
    enabled: bool = False
    model_path: str = "models/yolo11n.pt"
    imgsz: int = 320
    conf_threshold: float = 0.40
    iou_threshold: float = 0.45
    run_every_n_frames: int = 2
    device: str = "cpu"
    obstacle_classes: List[str] = field(default_factory=lambda: ["person"])
    person_safety_classes: List[str] = field(default_factory=lambda: ["person"])
    obstacle_area_threshold: float = 0.12


@dataclass
class DepthConfig:
    enabled: bool = True
    model_path: str = "models/midas_v21_small_256.onnx"
    run_every_n_frames: int = 2
    num_bins: int = 24
    hfov_deg: float = 75.0
    close_threshold: float = 680.0
    tau_high: float = 0.28
    tau_low: float = 0.14
    inflate_bins: int = 2
    min_gap_bins: int = 4


@dataclass
class VisionConfig:
    aruco: ArucoConfig = field(default_factory=ArucoConfig)
    yolo: YoloConfig = field(default_factory=YoloConfig)
    depth: DepthConfig = field(default_factory=DepthConfig)


@dataclass
class NavigationConfig:
    kp_xy: float = 0.85
    kp_yaw: float = 0.60
    deadband_xy: float = 0.08
    deadband_yaw_deg: float = 6.0
    max_vxy: float = 0.60
    max_vz: float = 0.40
    max_yaw_rate: float = 0.50
    smoothing_alpha: float = 0.35
    align_hold_sec: float = 1.5
    descend_target_dist_m: float = 0.45
    drop_hold_sec: float = 2.0
    target_lost_timeout_sec: float = 2.5
    auto_start_mission: bool = True


@dataclass
class FlightLinkConfig:
    backend: str = "mock"
    send_rate_hz: float = 20.0
    serial_port: str = "COM3"
    serial_baud: int = 115200
    tcp_host: str = "192.168.4.1"
    tcp_port: int = 3333


@dataclass
class WebStreamConfig:
    enabled: bool = True
    host: str = "0.0.0.0"
    port: int = 8000
    jpeg_quality: int = 75


@dataclass
class UiConfig:
    show_window: bool = True
    web_stream: WebStreamConfig = field(default_factory=WebStreamConfig)


@dataclass
class LoggingConfig:
    enabled: bool = True
    dir: str = "logs"


@dataclass
class AppConfig:
    profile: str = "pc_webcam"
    camera: CameraConfig = field(default_factory=CameraConfig)
    vision: VisionConfig = field(default_factory=VisionConfig)
    navigation: NavigationConfig = field(default_factory=NavigationConfig)
    flight_link: FlightLinkConfig = field(default_factory=FlightLinkConfig)
    ui: UiConfig = field(default_factory=UiConfig)
    logging: LoggingConfig = field(default_factory=LoggingConfig)


def _merge_dataclass(cls: type, data: dict[str, Any] | None) -> Any:
    if not data:
        return cls()
    valid_fields = {f.name for f in cls.__dataclass_fields__.values()}
    filtered = {k: v for k, v in data.items() if k in valid_fields}
    return cls(**filtered)


def load_config(config_path: str | Path) -> AppConfig:
    """Đọc file YAML và trả về đối tượng AppConfig đã chuẩn hóa."""
    path = Path(config_path)
    if not path.is_absolute():
        path = PROJECT_ROOT / path
    if not path.exists():
        raise FileNotFoundError(f"Không tìm thấy file cấu hình: {path}")

    with path.open("r", encoding="utf-8") as f:
        raw: dict[str, Any] = yaml.safe_load(f) or {}

    vision_raw = raw.get("vision", {}) or {}
    ui_raw = raw.get("ui", {}) or {}

    return AppConfig(
        profile=raw.get("profile", "custom"),
        camera=_merge_dataclass(CameraConfig, raw.get("camera")),
        vision=VisionConfig(
            aruco=_merge_dataclass(ArucoConfig, vision_raw.get("aruco")),
            yolo=_merge_dataclass(YoloConfig, vision_raw.get("yolo")),
            depth=_merge_dataclass(DepthConfig, vision_raw.get("depth")),
        ),
        navigation=_merge_dataclass(NavigationConfig, raw.get("navigation")),
        flight_link=_merge_dataclass(FlightLinkConfig, raw.get("flight_link")),
        ui=UiConfig(
            show_window=bool(ui_raw.get("show_window", True)),
            web_stream=_merge_dataclass(WebStreamConfig, ui_raw.get("web_stream")),
        ),
        logging=_merge_dataclass(LoggingConfig, raw.get("logging")),
    )
