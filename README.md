# DroneVision

Phần thị giác AI và mô phỏng của dự án **AI-Powered Smart Delivery Drone System**.
Phần firmware ESP32 và app điều khiển nằm ở repo riêng: [MiniDrone](https://github.com/hlqkhanh/MiniDrone).

| Thư mục | Vai trò |
|---|---|
| [`DronePi/`](DronePi) | Máy tính phụ chạy trên Raspberry Pi hoặc laptop: camera, ArUco hạ cánh chính xác, YOLO11n, MiDaS + VFH+ né vật cản, state machine giao hàng, web dashboard `:8000`, link UART CRC16 |
| [`DroneSim/`](DroneSim) | Mô phỏng 3D Gazebo Harmonic (WSL2): tòa nhà 4 và 5 tầng, autopilot MiDaS + VFH+ |

## Chạy nhanh DronePi (Windows)

```powershell
cd DronePi
python -m venv .venv
.\.venv\Scripts\pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pytest -v
.\.venv\Scripts\python.exe src\main.py --config config\pc_webcam.yaml --yolo
```

Webcam điện thoại (app IP Webcam): thêm `--source "http://<IP>:8080/video"`.

## Model cần tải riêng (không nằm trong git)

Sau khi clone, chạy 1 lệnh để tải đủ model về đúng thư mục:

```powershell
python tools/download_models.py
```

Script tải về các file sau (bỏ qua file đã có):

- `DronePi/models/yolo11n.pt`: YOLO11n (~5 MB, từ Ultralytics)
- `DronePi/models/midas_v21_small_256.onnx`: Intel MiDaS v2.1 Small (~63 MB, từ Release `models-v1` của repo này)
- `DroneSim/models/midas_v21_small_256.onnx`: tự chép từ file MiDaS ở trên
- `DronePi/exports/exports/atrium-five-floors.glb`: mô hình tòa nhà 5 tầng của nhóm (~21 MB, từ Release `models-v1`)

## Mô phỏng Gazebo

```powershell
cd DroneSim
powershell -ExecutionPolicy Bypass -File .\run_atrium5.ps1            # cửa sổ 1: Gazebo
powershell -ExecutionPolicy Bypass -File .\run_atrium5_autopilot.ps1  # cửa sổ 2: autopilot + dashboard
```

Bản Penrose 4 tầng: `run_penrose.ps1` và `run_penrose_autopilot.ps1`. Dashboard tại `http://localhost:8000`.
