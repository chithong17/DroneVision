# Kế Hoạch Phát Triển Hệ Thống `DronePi` (Raspberry Pi Companion Computer)

> **Mục tiêu:** Xây dựng phần mềm **hoàn chỉnh, chạy thật được trên Raspberry Pi** cho đồ án Drone giao hàng (AI nhận diện vật thể, tránh vật cản, căn tâm bãi đáp, điều hướng nhiệm vụ, giao tiếp ESP32), đồng thời **phát triển và kiểm thử 100% logic ngay trên Laptop** bằng webcam hoặc camera điện thoại trước khi nạp lên Raspberry Pi.

---

## 1. Nguyên tắc thiết kế (Laptop → Raspberry Pi không phải viết lại code)

1. **Tách lớp phần cứng (Hardware Abstraction):**
   - Camera, AI model, và đường truyền xuống ESP32 đều đi qua interface chuẩn.
   - Chuyển từ Laptop sang Raspberry Pi chỉ cần đổi file cấu hình (`config/pc_webcam.yaml` → `config/pi_drone.yaml`), **không sửa code nghiệp vụ**.
2. **Tối ưu cho tài nguyên Raspberry Pi ngay từ đầu:**
   - Camera chạy độ phân giải hợp lý (`640×480`), AI chạy model nhẹ (**YOLOv8n / YOLO11n**, hỗ trợ xuất **ONNX / NCNN** cho CPU ARM).
   - Tách luồng đọc camera và suy luận AI để không bị nghẽn khung hình.
3. **Quan sát & debug không cần màn hình gắn vào Pi:**
   - Tích hợp **Web Stream (MJPEG)** nhẹ chạy ở cổng HTTP (ví dụ `:8000`) kèm HUD (khung AI, tâm ArUco, mũi tên lệnh bay, FPS, trạng thái nhiệm vụ) để mở xem ngay trên trình duyệt laptop/điện thoại qua Wi-Fi.
4. **An toàn (Failsafe) là bắt buộc:**
   - Mọi lệnh gửi sang ESP32 đều có **heartbeat**, **checksum (CRC)** và **giới hạn biên** (`vx, vy, vz, yaw_rate`).
   - Nếu mất mục tiêu quá thời gian cho phép hoặc lỗi camera → tự chuyển trạng thái `HOVER` / `FAILSAFE`.

---

## 2. Kiến trúc tổng thể hệ thống

```text
[Camera: Webcam / IP Cam / PiCam]
               │
               ▼
   ┌───────────────────────┐
   │    Vision Pipeline    │
   │  - ArUco Tracker      │  (căn tâm bãi đáp, độ lệch dx/dy/yaw/z)
   │  - YOLO Detector      │  (nhận diện vật thể / người / vật cản)
   └───────────┬───────────┘
               │  (detections + target pose)
               ▼
   ┌───────────────────────┐
   │  Navigation & Mission │
   │  - State Machine      │  (IDLE -> SEARCH -> APPROACH -> ALIGN -> DESCEND -> DROP -> RTL)
   │  - Guidance Control   │  (tính lệnh vx, vy, vz, yaw_rate + lọc mượt)
   └───────────┬───────────┘
               │  (ControlCommand)
               ├─────────────────────────────────► [HUD + Web Stream (:8000) + CSV Logger]
               ▼
   ┌───────────────────────┐
   │     Flight Link       │
   │  - MockLink (Laptop)  │  (in lệnh, mô phỏng phản hồi drone)
   │  - SerialLink (Pi)    │  (UART TX/RX <-> ESP32, gói tin + CRC + Heartbeat)
   │  - TcpLink (Tùy chọn) │  (Wi-Fi TCP tương thích MiniDrone)
   └───────────────────────┘
```

---

## 3. Cấu trúc thư mục `DronePi/`

```text
DronePi/
├── PLAN.md                     # File kế hoạch này
├── README.md                   # Hướng dẫn cài đặt & chạy nhanh trên Laptop và Raspberry Pi
├── requirements.txt            # Thư viện Python dùng chung
├── config/
│   ├── pc_webcam.yaml          # Cấu hình test trên Laptop (Webcam / IP Webcam điện thoại)
│   └── pi_drone.yaml           # Cấu hình chạy thật trên Raspberry Pi + ESP32
├── src/
│   ├── main.py                 # Chương trình chính (--config config/pc_webcam.yaml)
│   ├── config_loader.py        # Đọc & kiểm tra file cấu hình YAML
│   ├── camera/
│   │   ├── base.py             # Interface CameraSource (đọc frame + metadata)
│   │   ├── opencv_cam.py       # Webcam laptop, USB cam, hoặc IP Webcam điện thoại
│   │   └── picam2.py           # Raspberry Pi Camera CSI (Picamera2, chỉ nạp trên Pi)
│   ├── vision/
│   │   ├── aruco_tracker.py    # Phát hiện mã ArUco bãi đáp -> (dx, dy, yaw, dist)
│   │   ├── yolo_detector.py    # Nhận diện vật thể/vật cản (YOLOv8n/11n, ONNX/NCNN)
│   │   └── obstacle_zone.py    # Phân vùng vật cản (Trái / Giữa / Phải)
│   ├── navigation/
│   │   ├── state_machine.py    # Máy trạng thái nhiệm vụ giao hàng + Failsafe
│   │   └── guidance.py         # Tính lệnh điều hướng (vx, vy, vz, yaw_rate) từ sai số ảnh
│   ├── link/
│   │   ├── protocol.py         # Định dạng gói tin Pi <-> ESP32 (Header, Payload, CRC16, Heartbeat)
│   │   ├── mock_link.py        # Giả lập Flight Controller để test trên Laptop
│   │   ├── serial_link.py      # Giao tiếp UART thật (Pi <-> ESP32)
│   │   └── tcp_link.py         # Giao tiếp TCP (tùy chọn test qua Wi-Fi)
│   ├── ui/
│   │   ├── hud.py              # Vẽ HUD: tâm ngắm, mũi tên điều hướng, box AI, trạng thái, FPS
│   │   └── web_stream.py       # Web Server MJPEG nhẹ xem trực tiếp qua trình duyệt
│   └── utils/
│       ├── fps.py              # Đo FPS & độ trễ từng bước (camera / vision / total)
│       └── logger.py           # Ghi log CSV để phân tích & đưa vào báo cáo đồ án
├── tools/
│   ├── generate_aruco.py       # Tạo ảnh mã ArUco PNG để in ra hoặc mở trên điện thoại test
│   └── benchmark_pi.py         # Script đo hiệu năng thật trên Raspberry Pi
└── tests/
    ├── test_guidance.py        # Kiểm thử bộ tính lệnh điều hướng
    ├── test_state_machine.py   # Kiểm thử chuyển trạng thái & Failsafe
    └── test_protocol.py        # Kiểm thử đóng gói/giải mã & CRC giao thức Pi <-> ESP32
```

---

## 4. Lộ trình triển khai theo từng giai đoạn (6 Phase)

### Phase 0 — Chuẩn bị môi trường & Khung dự án
- **Mục tiêu:** Máy tính chạy được Python 3.11 trong môi trường ảo `.venv` sạch sẽ, cài xong thư viện nền tảng.
- **Công việc:**
  - Cài **Python 3.11** (phiên bản tương thích tốt nhất giữa Windows và Raspberry Pi OS Bookworm).
  - Tạo cấu trúc thư mục `DronePi/`, `requirements.txt`, `config/pc_webcam.yaml`, `config/pi_drone.yaml`.
- **Tiêu chí xong:** Chạy lệnh `python src/main.py --help` hoạt động không lỗi.

### Phase 1 — Camera + HUD + Web Stream
- **Mục tiêu:** Đọc hình mượt từ webcam laptop hoặc camera điện thoại, vẽ HUD và xem được qua trình duyệt.
- **Công việc:**
  - Cài đặt `camera/base.py`, `camera/opencv_cam.py` (hỗ trợ webcam index `0` và URL RTSP/MJPEG từ app IP Webcam), và khung `camera/picam2.py`.
  - Cài đặt `ui/hud.py` (tâm ảnh, FPS, trạng thái) và `ui/web_stream.py` (mở `http://localhost:8000` xem video trực tiếp).
- **Tiêu chí xong:** Mở được webcam laptop (hoặc điện thoại), hiển thị FPS ổn định trên cả cửa sổ OpenCV và trình duyệt web.

### Phase 2 — Nhận diện bãi đáp ArUco & Dẫn đường căn tâm
- **Mục tiêu:** Cầm camera (hoặc giơ tờ mã ArUco trước webcam) là hệ thống tính ra chính xác drone cần bay hướng nào để căn đúng tâm bãi đáp.
- **Công việc:**
  - Viết `tools/generate_aruco.py` để tạo mã ArUco bãi đáp (ví dụ ID `0` = điểm giao hàng, ID `1` = điểm xuất phát Home).
  - Viết `vision/aruco_tracker.py`: phát hiện marker, tính độ lệch chuẩn hóa `(ex, ey)` trong khoảng `[-1, 1]`, góc lệch `yaw`, và ước lượng khoảng cách tương đối theo kích thước marker.
  - Viết `navigation/guidance.py`: bộ điều khiển P (có deadband & lọc mượt) chuyển `(ex, ey, yaw)` thành lệnh `(vx, vy, vz, yaw_rate)` và vẽ mũi tên chỉ hướng lên HUD.
- **Tiêu chí xong:** Di chuyển mã ArUco sang trái/phải/trên/dưới → HUD báo đúng hướng điều chỉnh và báo `LOCKED / READY TO LAND` khi vào vùng tâm.

### Phase 3 — AI Nhận diện vật thể & Tránh vật cản (YOLO)
- **Mục tiêu:** Phát hiện vật thể/người/vật cản theo thời gian thực và cảnh báo vùng nguy hiểm mà không làm treo luồng điều khiển.
- **Công việc:**
  - Viết `vision/yolo_detector.py` dùng **YOLOv8n / YOLO11n** (hỗ trợ chạy `.pt` trên PC và `.onnx` / `ncnn` khi lên Raspberry Pi).
  - Tùy chọn chạy AI theo chu kỳ (ví dụ chạy mỗi N frame hoặc chạy ở thread riêng) để giữ mượt luồng camera + ArUco.
  - Viết `vision/obstacle_zone.py`: chia khung hình thành 3 vùng (Trái / Giữa / Phải), nếu có vật cản lớn ở vùng giữa thì đề xuất hướng né (trái/phải/dừng).
- **Tiêu chí xong:** Giơ đồ vật/người trước webcam → vẽ bounding box, nhãn, độ tin cậy, và hiển thị cảnh báo vùng vật cản.

### Phase 4 — Mission State Machine (Nhiệm vụ giao hàng) + Mock Drone + Unit Test
- **Mục tiêu:** Mô phỏng trọn vẹn kịch bản một chuyến bay giao hàng từ lúc tìm bãi đáp → căn tâm → hạ độ cao → thả hàng → quay về.
- **Công việc:**
  - Viết `navigation/state_machine.py` với các trạng thái:
    `IDLE` → `SEARCH` → `APPROACH` → `ALIGN` → `DESCEND` → `DROP` → `RTL` → `FAILSAFE`.
  - Viết `link/mock_link.py`: nhận lệnh từ State Machine, mô phỏng trạng thái drone (độ cao ảo, trạng thái thả hàng), ghi log ra `logs/`.
  - Viết unit test trong `tests/` (`test_guidance.py`, `test_state_machine.py`, `test_protocol.py`) để đảm bảo logic không bị lỗi ngầm.
- **Tiêu chí xong:** Chạy trọn kịch bản giao hàng bằng tay (giơ/di chuyển mã ArUco trước camera) thấy trạng thái chuyển mượt đúng logic, và toàn bộ `pytest` pass 100%.

### Phase 5 — Giao thức Pi ↔ ESP32 & Chạy thật trên Raspberry Pi
- **Mục tiêu:** Đưa toàn bộ code lên Raspberry Pi, đo hiệu năng thật, và sẵn sàng cắm dây UART nối sang ESP32.
- **Công việc:**
  - Hoàn thiện `link/protocol.py` (gói tin gọn nhẹ có `Header + Seq + vx/vy/vz/yaw + Flags + CRC16`, tần số 20 Hz, timeout 300 ms trên ESP32) và `link/serial_link.py` (dùng `pyserial`).
  - Viết `tools/benchmark_pi.py` để đo FPS thật trên Raspberry Pi cho từng chế độ: `Camera only`, `Camera + ArUco`, `Camera + YOLO (ONNX/NCNN)`.
  - Viết `README.md` hướng dẫn từng bước cài đặt trên Raspberry Pi OS 64-bit, bật UART, bật SSH, và chạy tự động.
- **Tiêu chí xong:** Kéo repo về Raspberry Pi, chạy `python src/main.py --config config/pi_drone.yaml`, xem được Web Stream mượt từ laptop qua Wi-Fi và kiểm chứng gói tin UART xuất ra đúng chuẩn.

---

## 5. Kết nối với phần ESP32 (`MiniDrone/`) sau này

Khi phần cứng drone và firmware cân bằng trên ESP32 ổn định:
- **Pi** chỉ gửi lệnh mức cao dạng chuẩn hóa: `(vx, vy, vz, yaw_rate, mission_flag)` hoặc `(roll_target, pitch_target, yaw_rate, throttle_delta)` qua **UART** ở tốc độ 20 Hz.
- **ESP32** vẫn giữ toàn quyền an toàn:
  - Chạy vòng PID cân bằng ở 200 Hz.
  - Nếu quá 300 ms không nhận được gói tin hợp lệ (CRC đúng) từ Pi → ESP32 tự đưa lệnh điều hướng về `0` (giữ thăng bằng tại chỗ / hạ cánh an toàn).
  - Nút `STOP` khẩn cấp trên tay cầm/app luôn có quyền ưu tiên cao nhất, cắt quyền của Pi ngay lập tức.
