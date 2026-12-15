# DronePi — Hệ Thống Thị Giác AI & Điều Hướng (Laptop → Raspberry Pi)

Dự án phần mềm cho **Raspberry Pi (Companion Computer)** trên drone giao hàng:
- Đọc camera thời gian thực (Webcam laptop, IP Webcam điện thoại, USB camera, hoặc Pi Camera CSI).
- Nhận diện bãi đáp **ArUco** & dẫn đường căn tâm chính xác (*Precision Landing*).
- Nhận diện vật thể / người / vật cản bằng **YOLO nhẹ** (hỗ trợ ONNX/NCNN trên Raspberry Pi).
- Máy trạng thái nhiệm vụ giao hàng: `IDLE → SEARCH → APPROACH → ALIGN → DESCEND → DROP → RTL → DONE` + `FAILSAFE`.
- **Web Live Monitor (`http://<ip>:8000`)** xem camera + HUD trực tiếp từ trình duyệt (không cần cắm màn hình vào Pi).
- Giao tiếp nhị phân **UART (`SerialLink`)** có **CRC16 + Heartbeat** nối sang ESP32, và **`MockLink`** giả lập để test trọn quy trình trên laptop.

---

## 1. Chạy thử ngay trên Laptop (Windows — toàn bộ nằm trên ổ D)

Môi trường Python 3.11 và thư viện đã được cài gọn trong `DronePi\.venv` trên ổ **D** (không tốn ổ C).

### Bước 1: Tạo ảnh mã ArUco bãi đáp để test
```powershell
cd D:\FPTDocuments\Semester_8\Drone\DronePi
.\.venv\Scripts\python.exe tools\generate_aruco.py
```
Ảnh sẽ được tạo tại `DronePi\assets\aruco\`:
- `aruco_id0_delivery.png` — Bãi đáp giao hàng (**ID 0**)
- `aruco_id1_home.png` — Điểm xuất phát (**ID 1**)

Bạn có thể **in ra giấy** hoặc **mở thẳng ảnh lên màn hình điện thoại** rồi giơ trước webcam để test!

### Bước 2: Chạy chương trình với Webcam Laptop
```powershell
.\.venv\Scripts\python.exe src\main.py --config config\pc_webcam.yaml
```
- Mở trình duyệt vào **`http://localhost:8000`** để xem giao diện Web Monitor.
- Phím tắt trên cửa sổ OpenCV:
  - `S`: Bắt đầu nhiệm vụ (`SEARCH`)
  - `R`: Reset về `IDLE`
  - `E`: Kích hoạt `FAILSAFE` khẩn cấp
  - `Q` hoặc `ESC`: Thoát

### Dùng Camera Điện Thoại thay cho Webcam Laptop (rất giống drone bay thật)
1. Cài app **IP Webcam** (Android) trên điện thoại, bắt chung Wi-Fi với laptop, bấm *Start Server*.
2. Chạy lệnh kèm URL hiển thị trên điện thoại:
```powershell
.\.venv\Scripts\python.exe src\main.py --config config\pc_webcam.yaml --source "http://192.168.1.25:8080/video"
```

### Bước 3 (Tùy chọn): Cài thêm AI YOLO bản CPU nhẹ trên ổ D
Chỉ chạy lệnh này khi bạn muốn bật nhận diện vật thể/người bằng YOLO (dùng PyTorch CPU ~180MB, lưu hoàn toàn trên ổ D):
```powershell
$env:UV_CACHE_DIR = "D:\FPTDocuments\Semester_8\Drone\.tmp\uv-cache"
.\.tools\uv\uv.exe pip install --python .venv\Scripts\python.exe --extra-index-url https://download.pytorch.org/whl/cpu torch torchvision ultralytics
```
Sau đó chạy bật YOLO:
```powershell
.\.venv\Scripts\python.exe src\main.py --config config\pc_webcam.yaml --yolo
```

---

## 2. Chạy Unit Test & Benchmark

```powershell
.\.venv\Scripts\python.exe -m pytest -v
.\.venv\Scripts\python.exe tools\benchmark_pi.py
```

---

## 3. Đưa lên Raspberry Pi chạy thật (Raspberry Pi OS 64-bit)

### Bước 1: Chuẩn bị Raspberry Pi (làm 1 lần)
1. Nạp **Raspberry Pi OS (64-bit)** lên thẻ nhớ bằng *Raspberry Pi Imager*, điền sẵn Wi-Fi + bật **SSH**.
2. SSH vào Pi từ laptop:
   ```bash
   ssh pi@raspberrypi.local
   ```
3. (Nếu nối dây UART với ESP32) bật cổng serial:
   ```bash
   sudo raspi-config
   # Interface Options -> Serial Port -> Login shell: No -> Hardware serial: Yes -> Reboot
   ```
4. (Nếu dùng Pi Camera cáp CSI) cài `picamera2`:
   ```bash
   sudo apt update && sudo apt install -y python3-picamera2 python3-venv
   ```

### Bước 2: Cài môi trường & chạy `DronePi` trên Raspberry Pi
```bash
cd ~/DronePi
python3 -m venv --system-site-packages .venv
source .venv/bin/activate
pip install -r requirements.txt

# Đo FPS thực tế trên Pi
python tools/benchmark_pi.py

# Chạy thật (dùng Pi Camera + UART nối ESP32 + Web Stream)
python src/main.py --config config/pi_drone.yaml
```
Mở trình duyệt trên laptop vào **`http://raspberrypi.local:8000`** để theo dõi trực tiếp!

> **Mẹo tăng tốc YOLO trên Raspberry Pi:** Sau khi cài `ultralytics`, xuất model sang định dạng **NCNN** để chạy nhanh gấp 2–3 lần trên CPU ARM:
> ```bash
> yolo export model=yolo11n.pt format=ncnn imgsz=320
> ```
> rồi trỏ `vision.yolo.model_path` trong `config/pi_drone.yaml` tới thư mục `models/yolo11n_ncnn_model`.
