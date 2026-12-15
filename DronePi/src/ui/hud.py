"""Vẽ HUD trực quan lên khung hình: tâm ngắm, ArUco, YOLO, mũi tên điều hướng, trạng thái."""

from __future__ import annotations

from typing import List, Optional

import cv2
import numpy as np

from src.config_loader import NavigationConfig
from src.navigation.state_machine import MissionState, MissionStepOutput
from src.vision.aruco_tracker import ArucoDetection
from src.vision.depth_vfh import DepthVfhResult
from src.vision.obstacle_zone import ObstacleAdvice
from src.vision.yolo_detector import Detection

_STATE_COLORS = {
    MissionState.IDLE: (180, 180, 180),
    MissionState.SEARCH: (0, 215, 255),
    MissionState.APPROACH: (255, 190, 0),
    MissionState.ALIGN: (0, 255, 128),
    MissionState.DESCEND: (0, 200, 80),
    MissionState.DROP: (255, 100, 255),
    MissionState.RTL: (255, 150, 50),
    MissionState.DONE: (0, 255, 0),
    MissionState.FAILSAFE: (0, 0, 255),
}


def draw_hud(
    frame: np.ndarray,
    fps: float,
    mission_out: MissionStepOutput,
    nav_cfg: NavigationConfig,
    aruco_list: List[ArucoDetection],
    target_aruco: Optional[ArucoDetection],
    detections: List[Detection],
    obstacle: Optional[ObstacleAdvice],
    profile: str,
    depth_vfh: Optional[DepthVfhResult] = None,
) -> np.ndarray:
    canvas = frame.copy()
    h, w = canvas.shape[:2]
    cx, cy = w // 2, h // 2

    # 1. Vẽ 3 vùng kiểm tra vật cản (mờ)
    cv2.line(canvas, (w // 3, 0), (w // 3, h), (70, 70, 70), 1)
    cv2.line(canvas, (2 * w // 3, 0), (2 * w // 3, h), (70, 70, 70), 1)

    # 2. Vẽ vùng tâm deadband (hộp chấp nhận căn tâm)
    db_x = int(nav_cfg.deadband_xy * cx)
    db_y = int(nav_cfg.deadband_xy * cy)
    cv2.rectangle(canvas, (cx - db_x, cy - db_y), (cx + db_x, cy + db_y), (0, 255, 180), 1)
    cv2.drawMarker(canvas, (cx, cy), (0, 255, 180), cv2.MARKER_CROSS, 18, 1)

    # 3. Vẽ các khung YOLO
    for det in detections:
        x1, y1, x2, y2 = det.bbox_xyxy
        color = (0, 80, 255) if det.label.lower() == "person" else (255, 180, 0)
        cv2.rectangle(canvas, (x1, y1), (x2, y2), color, 2)
        tag = f"{det.label} {det.confidence:.2f}"
        cv2.putText(canvas, tag, (x1, max(18, y1 - 6)), cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 2)

    # 3b. Vẽ AI Depth Map (INFERNO) + khung DEPTH OBS + 24 cột Polar Histogram VFH+
    if depth_vfh is not None:
        for dx1, dy1, dx2, dy2 in depth_vfh.boxes:
            cv2.rectangle(canvas, (dx1, dy1), (dx2, dy2), (0, 60, 255), 2)
            cv2.putText(canvas, "DEPTH OBS", (dx1, max(70, dy1 - 4)), cv2.FONT_HERSHEY_SIMPLEX, 0.42, (0, 60, 255), 2)

        if depth_vfh.depth_vis is not None:
            d_thumb = cv2.resize(depth_vfh.depth_vis, (148, 110))
            cv2.putText(d_thumb, "AI DEPTH", (6, 17), cv2.FONT_HERSHEY_SIMPLEX, 0.44, (255, 255, 255), 1)
            canvas[60:170, 8:156] = d_thumb
            cv2.rectangle(canvas, (8, 60), (156, 170), (0, 215, 255), 2)

        # 24 cột Polar Histogram VFH+ ngay trên thanh footer
        n = len(depth_vfh.densities)
        bin_w = w / float(n)
        bar_base = h - 34
        for i in range(n):
            bx1, bx2 = int(i * bin_w) + 1, int((i + 1) * bin_w) - 1
            bh = max(4, int(min(1.0, depth_vfh.densities[i] * 2.2) * 52))
            if depth_vfh.chosen_bin == i:
                col = (0, 255, 255)
                bh = max(bh, 20)
            elif depth_vfh.blocked[i]:
                col = (0, 55, 235)
            else:
                col = (40, 200, 90)
            cv2.rectangle(canvas, (bx1, bar_base - bh), (bx2, bar_base), col, -1)

        if depth_vfh.action in ("SHIFT_LEFT", "SHIFT_RIGHT") and depth_vfh.chosen_bin is not None:
            tx = int((depth_vfh.chosen_bin + 0.5) * bin_w)
            cv2.arrowedLine(canvas, (cx, h - 94), (tx, h - 165), (0, 255, 255), 4, tipLength=0.3)
            lbl = f"<< NE TRAI ({depth_vfh.steer_deg:+.0f}d)" if depth_vfh.action == "SHIFT_LEFT" else f"NE PHAI >> ({depth_vfh.steer_deg:+.0f}d)"
            cv2.putText(canvas, lbl, (max(10, tx - 90), h - 175), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (0, 255, 255), 2)

    # 4. Vẽ các marker ArUco phát hiện được
    for mk in aruco_list:
        pts = mk.corners.astype(np.int32)
        is_target = target_aruco is not None and mk.marker_id == target_aruco.marker_id
        color = (0, 255, 0) if is_target else (180, 180, 180)
        cv2.polylines(canvas, [pts], True, color, 2)
        mx, my = int(mk.center_px[0]), int(mk.center_px[1])
        cv2.circle(canvas, (mx, my), 5, color, -1)
        if is_target:
            cv2.arrowedLine(canvas, (cx, cy), (mx, my), (0, 255, 255), 2, tipLength=0.18)
        cv2.putText(
            canvas,
            f"ID {mk.marker_id} | d={mk.distance_m:.2f}m | yaw={mk.yaw_deg:+.0f}deg",
            (mx - 60, max(20, my - 12)),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.48,
            color,
            2,
        )

    # 5. Vẽ mũi tên vector lệnh điều hướng (vx, vy)
    cmd = mission_out.command
    if abs(cmd.vx) > 0.02 or abs(cmd.vy) > 0.02:
        arrow_dx = int(cmd.vy * 110)
        arrow_dy = int(-cmd.vx * 110)
        cv2.arrowedLine(
            canvas,
            (cx, cy),
            (cx + arrow_dx, cy + arrow_dy),
            (255, 0, 255),
            3,
            tipLength=0.25,
        )

    # 6. Thanh thông tin trên cùng
    cv2.rectangle(canvas, (0, 0), (w, 56), (15, 23, 42), -1)
    state_color = _STATE_COLORS.get(mission_out.state, (255, 255, 255))
    cv2.putText(
        canvas,
        f"STATE: {mission_out.state.value}  |  CMD: {cmd.hint_text}",
        (10, 22),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.58,
        state_color,
        2,
    )
    cv2.putText(
        canvas,
        f"FPS: {fps:4.1f} | vx={cmd.vx:+.2f} vy={cmd.vy:+.2f} vz={cmd.vz:+.2f} yaw={cmd.yaw_rate:+.2f} | [{profile}]",
        (10, 45),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.46,
        (220, 230, 240),
        1,
    )

    # 7. Thanh trạng thái phía dưới
    cv2.rectangle(canvas, (0, h - 30), (w, h), (15, 23, 42), -1)
    obs_txt = f" | OBS: {obstacle.action}" if obstacle is not None else ""
    footer = f"Target ID:{mission_out.target_marker_id}{obs_txt} | Keys: [S]tart [R]eset [E]stop [Q]uit"
    cv2.putText(canvas, footer, (10, h - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.44, (190, 210, 230), 1)

    return canvas
