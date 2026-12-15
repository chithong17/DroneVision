"""Tạo ảnh mã ArUco (ID 0 = bãi đáp giao hàng, ID 1 = Home) để in ra hoặc mở trên điện thoại test."""

from __future__ import annotations

import argparse
from pathlib import Path

import cv2
import numpy as np


def generate_marker_image(
    marker_id: int,
    dict_name: str = "DICT_4X4_50",
    size_px: int = 500,
    border_px: int = 60,
    label: str = "",
) -> np.ndarray:
    dict_id = getattr(cv2.aruco, dict_name)
    dictionary = cv2.aruco.getPredefinedDictionary(dict_id)
    marker = cv2.aruco.generateImageMarker(dictionary, marker_id, size_px)

    canvas_h = size_px + border_px * 2 + 50
    canvas_w = size_px + border_px * 2
    canvas = np.full((canvas_h, canvas_w), 255, dtype=np.uint8)
    canvas[border_px : border_px + size_px, border_px : border_px + size_px] = marker

    caption = label or f"{dict_name} | ID = {marker_id}"
    cv2.putText(
        canvas,
        caption,
        (border_px, size_px + border_px + 38),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.8,
        (0,),
        2,
        cv2.LINE_AA,
    )
    return canvas


def main() -> None:
    parser = argparse.ArgumentParser(description="Sinh ảnh mã ArUco để test DronePi")
    parser.add_argument("--out", default="assets/aruco", help="Thư mục lưu ảnh PNG")
    parser.add_argument("--dict", default="DICT_4X4_50", help="Từ điển ArUco")
    args = parser.parse_args()

    out_dir = Path(__file__).resolve().parent.parent / args.out
    out_dir.mkdir(parents=True, exist_ok=True)

    specs = [
        (0, "aruco_id0_delivery.png", "DELIVERY PAD (ID 0)"),
        (1, "aruco_id1_home.png", "HOME PAD (ID 1)"),
    ]
    for mid, filename, title in specs:
        img = generate_marker_image(mid, dict_name=args.dict, label=title)
        target = out_dir / filename
        cv2.imwrite(str(target), img)
        print(f"Đã tạo: {target}")


if __name__ == "__main__":
    main()
