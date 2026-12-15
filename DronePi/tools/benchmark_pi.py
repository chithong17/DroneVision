"""Công cụ đo tốc độ thực tế (FPS) của ArUco và YOLO trên Laptop hoặc Raspberry Pi."""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

import numpy as np

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.config_loader import ArucoConfig, YoloConfig
from src.vision.aruco_tracker import ArucoTracker
from src.vision.yolo_detector import YoloDetector
from tools.generate_aruco import generate_marker_image


def benchmark_aruco(iters: int) -> None:
    marker_gray = generate_marker_image(0, size_px=240, border_px=40)
    frame = np.full((480, 640, 3), 220, dtype=np.uint8)
    h, w = marker_gray.shape[:2]
    frame[50 : 50 + h, 150 : 150 + w] = np.stack([marker_gray] * 3, axis=-1)

    tracker = ArucoTracker(ArucoConfig())
    # Warm-up
    for _ in range(5):
        tracker.detect(frame)

    t0 = time.perf_counter()
    detected_cnt = 0
    for _ in range(iters):
        res = tracker.detect(frame)
        if res:
            detected_cnt += 1
    elapsed = time.perf_counter() - t0
    fps = iters / max(elapsed, 1e-6)
    print(f"[Benchmark ArUco 640x480] {iters} frames in {elapsed:.2f}s -> {fps:.1f} FPS (detected {detected_cnt}/{iters})")


def benchmark_yolo(iters: int, model_path: str, imgsz: int) -> None:
    cfg = YoloConfig(enabled=True, model_path=model_path, imgsz=imgsz, run_every_n_frames=1)
    det = YoloDetector(cfg)
    if not det.is_available:
        print(f"[Benchmark YOLO] Bỏ qua: {det.status_message}")
        return

    frame = np.random.randint(0, 255, (480, 640, 3), dtype=np.uint8)
    # Warm-up
    det.detect(frame)

    t0 = time.perf_counter()
    for _ in range(iters):
        det.detect(frame)
    elapsed = time.perf_counter() - t0
    fps = iters / max(elapsed, 1e-6)
    print(f"[Benchmark YOLO ({model_path}, imgsz={imgsz})] {iters} frames in {elapsed:.2f}s -> {fps:.1f} FPS")


def main() -> None:
    parser = argparse.ArgumentParser(description="Đo FPS thực tế trên PC hoặc Raspberry Pi")
    parser.add_argument("--iters", type=int, default=60, help="Số vòng lặp test ArUco")
    parser.add_argument("--yolo", action="store_true", help="Chạy thêm benchmark YOLO")
    parser.add_argument("--model", default="models/yolo11n.pt", help="Đường dẫn model YOLO")
    parser.add_argument("--imgsz", type=int, default=320, help="Kích thước ảnh vào YOLO")
    args = parser.parse_args()

    benchmark_aruco(args.iters)
    if args.yolo:
        benchmark_yolo(max(10, args.iters // 3), args.model, args.imgsz)


if __name__ == "__main__":
    main()
