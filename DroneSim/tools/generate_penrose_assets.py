#!/usr/bin/env python3
"""Sinh texture sàn gạch ngôi sao Penrose xanh-kem và các mã ArUco (ID 0..6) cho Sảnh Penrose ĐH FPT."""

from __future__ import annotations

import math
from pathlib import Path

import cv2
import numpy as np

TEX_DIR = Path(__file__).resolve().parent.parent / "worlds" / "textures"


def generate_penrose_floor_texture(out_path: Path, size: int = 1024) -> None:
    """Tạo họa tiết gạch lát hình học ngôi sao xanh lục-xám & kem đặc trưng của Sảnh Penrose ĐH FPT."""
    img = np.full((size, size, 3), (218, 224, 212), dtype=np.uint8)  # nền kem sáng (BGR)
    step = 128
    teal_dark = (118, 128, 86)   # xanh rêu xám đậm (BGR)
    teal_mid = (148, 158, 118)   # xanh xám vừa
    cream = (224, 228, 218)      # kem
    line_col = (165, 172, 158)

    for gy in range(-1, size // step + 2):
        for gx in range(-1, size // step + 2):
            cx = int(gx * step + (step // 2 if gy % 2 else 0))
            cy = int(gy * step)
            # Vẽ ngôi sao 6 cánh / hình thoi đan xen giống gạch lát Penrose
            outer_r = int(step * 0.46)
            inner_r = int(step * 0.22)
            pts = []
            for k in range(12):
                ang = math.radians(k * 30.0)
                r = outer_r if k % 2 == 0 else inner_r
                pts.append([int(cx + r * math.cos(ang)), int(cy + r * math.sin(ang))])
            poly = np.array(pts, dtype=np.int32)
            col = teal_dark if (gx + gy) % 2 == 0 else teal_mid
            cv2.fillPoly(img, [poly], col)
            cv2.polylines(img, [poly], True, line_col, 2, cv2.LINE_AA)

            # Tâm kem nhỏ tạo chiều sâu 3D
            cv2.circle(img, (cx, cy), int(step * 0.11), cream, -1, cv2.LINE_AA)

    # Điểm nhấn 1 ngôi sao màu cam FPT nhỏ gần tâm (giống chấm cam giữa sàn trong ảnh thật!)
    c_star = []
    for k in range(10):
        ang = math.radians(k * 36.0 - 90.0)
        r = 26 if k % 2 == 0 else 12
        c_star.append([int(size // 2 + r * math.cos(ang)), int(size // 2 + r * math.sin(ang))])
    cv2.fillPoly(img, [np.array(c_star, dtype=np.int32)], (42, 110, 210))

    cv2.imwrite(str(out_path), img)
    print(f"Đã tạo texture sàn Penrose: {out_path}")


def generate_aruco_textures(out_dir: Path) -> None:
    dictionary = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50)
    labels = {
        0: ("aruco_id0_delivery.png", "F1 NORTH (ID 0)"),
        1: ("aruco_id1_home.png", "HOME H1 (ID 1)"),
        2: ("aruco_id2_home2.png", "HOME H2 (ID 2)"),
        3: ("aruco_id3_f2_east.png", "F2 EAST P201 (ID 3)"),
        4: ("aruco_id4_f2_west.png", "F2 WEST P205 (ID 4)"),
        5: ("aruco_id5_f3_east.png", "F3 EAST P301 (ID 5)"),
        6: ("aruco_id6_f4_west.png", "F4 WEST P402 (ID 6)"),
    }
    for mid, (fname, title) in labels.items():
        if hasattr(cv2.aruco, "generateImageMarker"):
            mk = cv2.aruco.generateImageMarker(dictionary, mid, 420)
        else:
            mk = np.zeros((420, 420), dtype=np.uint8)
            cv2.aruco.drawMarker(dictionary, mid, 420, mk, 1)
        canvas = np.full((520, 520), 255, dtype=np.uint8)
        canvas[35:455, 50:470] = mk
        cv2.putText(canvas, title, (55, 498), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0,), 2, cv2.LINE_AA)
        cv2.imwrite(str(out_dir / fname), canvas)
    print(f"Đã tạo {len(labels)} mã ArUco tại: {out_dir}")


def main() -> None:
    TEX_DIR.mkdir(parents=True, exist_ok=True)
    generate_penrose_floor_texture(TEX_DIR / "penrose_floor.png")
    generate_aruco_textures(TEX_DIR)


if __name__ == "__main__":
    main()
