# DroneSim — Mô Phỏng Drone 3D bằng Gazebo Harmonic (WSL2 trên ổ D)

Môi trường mô phỏng Gazebo Harmonic chạy trong **WSL2 `Ubuntu-Drone`** đặt toàn bộ đĩa ảo tại **`D:\WSL\Ubuntu-Drone`** (không tốn dung lượng ổ C).

## 1. Mở mô phỏng Gazebo ngay (1 lệnh trên Windows PowerShell)

```powershell
cd D:\FPTDocuments\Semester_8\Drone\DroneSim
powershell -ExecutionPolicy Bypass -File .\run_gazebo.ps1
```

Trong thế giới 3D `delivery_world.sdf` có sẵn:
- **Quadcopter `delivery_drone`** (2 cánh trước màu đỏ, 2 cánh sau màu xanh dương) có **camera nhìn thẳng xuống đất** (`/drone/camera`, 640×480 @ 25 FPS).
- **Bãi đáp Home (ArUco ID 1)** tại `(0, 0)`.
- **Bãi đáp Giao hàng (ArUco ID 0)** tại `(3.0, 0)`.
- **2 vật cản 3D** nằm dọc đường bay để test tránh vật cản.

## 2. Điều khiển thử Drone bay trong Gazebo bằng lệnh

Mở 1 cửa sổ PowerShell khác và gửi lệnh vận tốc `(vx, vy, vz, yaw_rate)` cho drone:

```powershell
# Bay tiến về phía bãi đáp giao hàng (vx = 0.5 m/s)
wsl -d Ubuntu-Drone -- gz topic -t /model/delivery_drone/cmd_vel -m gz.msgs.Twist -p "linear: {x: 0.5, y: 0.0, z: 0.0}"

# Dừng đứng im (Hover)
wsl -d Ubuntu-Drone -- gz topic -t /model/delivery_drone/cmd_vel -m gz.msgs.Twist -p "linear: {x: 0.0, y: 0.0, z: 0.0}"

# Hạ độ cao (vz = -0.3 m/s)
wsl -d Ubuntu-Drone -- gz topic -t /model/delivery_drone/cmd_vel -m gz.msgs.Twist -p "linear: {x: 0.0, y: 0.0, z: -0.3}"
```

## 3. Xem góc nhìn Camera dưới bụng Drone trong Gazebo
Trong cửa sổ Gazebo: bấm nút **⋮ (Plugins)** ở góc trên bên phải → tìm **`Image Display`** → chọn topic **`/drone/camera`** để thấy hình ảnh từ camera dưới bụng drone đang nhìn xuống mã ArUco!
