"""Điểm vào chính của hệ thống DronePi (chạy trên Laptop lẫn Raspberry Pi)."""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

import cv2

# Đảm bảo import theo gốc DronePi/ hoạt động dù chạy từ thư mục nào
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.camera.picam2 import create_camera
from src.config_loader import load_config
from src.link.mock_link import create_flight_link
from src.navigation.state_machine import DeliveryStateMachine
from src.ui.hud import draw_hud
from src.ui.web_stream import WebStreamServer
from src.utils.fps import FpsMeter
from src.utils.logger import CsvFlightLogger
from src.vision.aruco_tracker import ArucoTracker
from src.vision.depth_vfh import MidasDepthVfhPlanner
from src.vision.obstacle_zone import ObstacleAdvice, ObstacleAnalyzer
from src.vision.yolo_detector import YoloDetector


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="DronePi — Hệ thống thị giác AI & điều hướng cho Raspberry Pi / Laptop"
    )
    parser.add_argument(
        "--config",
        default="config/pc_webcam.yaml",
        help="Đường dẫn file YAML cấu hình (mặc định: config/pc_webcam.yaml)",
    )
    parser.add_argument(
        "--source",
        default=None,
        help="Ghi đè nguồn camera (ví dụ: 0 cho webcam, hoặc URL IP Webcam của điện thoại)",
    )
    parser.add_argument(
        "--no-window",
        action="store_true",
        help="Tắt cửa sổ OpenCV (chạy headless, chỉ xem qua Web Stream)",
    )
    parser.add_argument(
        "--yolo",
        action="store_true",
        help="Bật nhanh YOLO detector (ghi đè config)",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    cfg = load_config(args.config)

    if args.source is not None:
        cfg.camera.source = int(args.source) if args.source.isdigit() else args.source
    if args.no_window:
        cfg.ui.show_window = False
    if args.yolo:
        cfg.vision.yolo.enabled = True

    print(f"[DronePi] Profile: {cfg.profile} | Camera: {cfg.camera.backend} ({cfg.camera.source})")

    aruco = ArucoTracker(cfg.vision.aruco)
    yolo = YoloDetector(cfg.vision.yolo)
    depth_vfh = MidasDepthVfhPlanner(cfg.vision.depth)
    print(f"[DronePi] Vision AI: {yolo.status_message}")
    print(f"[DronePi] Depth VFH+: {depth_vfh.status_message}")
    obstacle_analyzer = ObstacleAnalyzer(cfg.vision.yolo)

    mission = DeliveryStateMachine(
        cfg.navigation,
        delivery_marker_id=cfg.vision.aruco.delivery_marker_id,
        home_marker_id=cfg.vision.aruco.home_marker_id,
    )
    link = create_flight_link(cfg.flight_link)
    web = WebStreamServer(cfg.ui.web_stream)
    logger = CsvFlightLogger(cfg.logging.enabled, cfg.logging.dir)
    fps_meter = FpsMeter()

    camera = create_camera(cfg.camera)
    try:
        camera.open()
        link.connect()
        web.start()
        if cfg.ui.web_stream.enabled:
            print(f"[DronePi] Web Monitor đang chạy tại: http://localhost:{cfg.ui.web_stream.port}")
        if logger.path:
            print(f"[DronePi] Đang ghi log CSV tại: {logger.path}")
        print("[DronePi] Phím tắt trên cửa sổ OpenCV: [S] Start | [R] Reset | [E] Failsafe | [Q] Thoát")

        while True:
            # 0. Xử lý lệnh từ Web Monitor (nếu người dùng bấm nút trên trình duyệt)
            while True:
                web_cmd = web.pop_command()
                if web_cmd is None:
                    break
                if web_cmd == "start":
                    mission.start_mission()
                    print("[DronePi][Web] Mission STARTED -> SEARCH")
                elif web_cmd == "reset":
                    mission.reset_to_idle()
                    print("[DronePi][Web] Mission RESET -> IDLE")
                elif web_cmd == "failsafe":
                    mission.trigger_failsafe("Người dùng bấm FAILSAFE trên Web")
                    print("[DronePi][Web] FAILSAFE TRIGGERED")
                elif web_cmd == "toggle_yolo":
                    new_state = yolo.set_enabled(not yolo.is_enabled)
                    print(f"[DronePi][Web] YOLO enabled = {new_state}")

            pkt = camera.read()
            if pkt is None:
                time.sleep(0.01)
                continue

            fps = fps_meter.tick()
            now_ts = pkt.timestamp

            # 1. Vision
            aruco_list = aruco.detect(pkt.frame)
            target_id = mission.active_target_marker_id
            target_aruco = next((m for m in aruco_list if m.marker_id == target_id), None)

            detections = yolo.detect(pkt.frame)
            yolo_obs = obstacle_analyzer.analyze(detections, pkt.width) if detections else None
            depth_res = depth_vfh.analyze(pkt.frame)

            # Hợp nhất tín hiệu tránh vật cản: ưu tiên STOP_PERSON của YOLO, sau đó đến AI Depth VFH+
            obstacle = yolo_obs
            if (obstacle is None or obstacle.action == "CLEAR") and depth_res is not None and depth_res.action != "CLEAR":
                obstacle = ObstacleAdvice(
                    action=depth_res.action,
                    person_detected=False,
                    left_load=0.0,
                    center_load=1.0,
                    right_load=0.0,
                    reason=f"AI Depth VFH+ ({depth_res.steer_deg:+.0f}°) -> {depth_res.action}",
                )

            # 2. Navigation & State Machine
            mission_out = mission.step(now_ts, target_aruco, obstacle)

            # 3. Gửi lệnh xuống Flight Link (Mock / UART / TCP)
            link.send_command(mission_out.command)
            telem = link.get_telemetry()

            # 4. Vẽ HUD + cập nhật Web Stream + ghi log
            hud_frame = draw_hud(
                frame=pkt.frame,
                fps=fps,
                mission_out=mission_out,
                nav_cfg=cfg.navigation,
                aruco_list=aruco_list,
                target_aruco=target_aruco,
                detections=detections,
                obstacle=obstacle,
                profile=cfg.profile,
                depth_vfh=depth_res,
            )

            status_payload = {
                "profile": cfg.profile,
                "fps": round(fps, 1),
                "state": mission_out.state.value,
                "note": mission_out.status_note,
                "hint": mission_out.command.hint_text,
                "cmd": {
                    "vx": mission_out.command.vx,
                    "vy": mission_out.command.vy,
                    "vz": mission_out.command.vz,
                    "yaw_rate": mission_out.command.yaw_rate,
                    "flags": mission_out.command.flags,
                },
                "target_aruco": (
                    {
                        "id": target_aruco.marker_id,
                        "ex": round(target_aruco.error_x, 3),
                        "ey": round(target_aruco.error_y, 3),
                        "yaw_deg": round(target_aruco.yaw_deg, 1),
                        "dist_m": round(target_aruco.distance_m, 2),
                    }
                    if target_aruco
                    else None
                ),
                "obstacle": obstacle.action if obstacle else "CLEAR",
                "detections": len(detections),
                "yolo_enabled": yolo.is_enabled,
                "yolo_status": yolo.status_message,
                "link": {
                    "backend": cfg.flight_link.backend,
                    "connected": telem.connected,
                    "packets_sent": telem.packets_sent,
                    "mock_alt_m": round(telem.altitude_m, 2),
                },
            }
            web.update(hud_frame, status_payload)

            logger.write(
                {
                    "ts_mono": f"{now_ts:.4f}",
                    "fps": f"{fps:.2f}",
                    "state": mission_out.state.value,
                    "aruco_detected": int(target_aruco is not None),
                    "aruco_id": target_aruco.marker_id if target_aruco else -1,
                    "aruco_ex": f"{target_aruco.error_x:.4f}" if target_aruco else "",
                    "aruco_ey": f"{target_aruco.error_y:.4f}" if target_aruco else "",
                    "aruco_yaw_deg": f"{target_aruco.yaw_deg:.2f}" if target_aruco else "",
                    "aruco_dist_m": f"{target_aruco.distance_m:.3f}" if target_aruco else "",
                    "obstacle_action": obstacle.action if obstacle else "CLEAR",
                    "num_detections": len(detections),
                    "cmd_vx": mission_out.command.vx,
                    "cmd_vy": mission_out.command.vy,
                    "cmd_vz": mission_out.command.vz,
                    "cmd_yaw_rate": mission_out.command.yaw_rate,
                    "cmd_flags": mission_out.command.flags,
                    "mock_alt_m": f"{telem.altitude_m:.2f}",
                }
            )

            if cfg.ui.show_window:
                cv2.imshow("DronePi — Vision & Navigation", hud_frame)
                key = cv2.waitKey(1) & 0xFF
                if key in (ord("q"), 27):
                    break
                elif key == ord("s"):
                    mission.start_mission()
                    print("[DronePi] Mission STARTED -> SEARCH")
                elif key == ord("r"):
                    mission.reset_to_idle()
                    print("[DronePi] Mission RESET -> IDLE")
                elif key == ord("e"):
                    mission.trigger_failsafe("Người dùng nhấn phím E (Failsafe)")
                    print("[DronePi] FAILSAFE TRIGGERED")

    except KeyboardInterrupt:
        print("\n[DronePi] Đã dừng bằng Ctrl+C.")
    finally:
        camera.close()
        link.close()
        web.stop()
        logger.close()
        if cfg.ui.show_window:
            cv2.destroyAllWindows()

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
