# Khởi chạy Gazebo Harmonic trên WSL2 Ubuntu (ổ D) với thế giới mô phỏng Drone giao hàng
$ErrorActionPreference = "Stop"

# Chép texture ArUco từ DronePi nếu chưa có
$texDir = "D:\FPTDocuments\Semester_8\Drone\DroneSim\worlds\textures"
New-Item -ItemType Directory -Force -Path $texDir | Out-Null
Copy-Item "D:\FPTDocuments\Semester_8\Drone\DronePi\assets\aruco\aruco_id0_delivery.png" "$texDir\" -Force
Copy-Item "D:\FPTDocuments\Semester_8\Drone\DronePi\assets\aruco\aruco_id1_home.png" "$texDir\" -Force

Write-Host "Đang mở Gazebo Harmonic (delivery_world.sdf) trong WSL2 Ubuntu-Drone..." -ForegroundColor Cyan
Write-Host "Mẹo: Bấm nút Play (tam giác góc dưới trái) để bắt đầu mô phỏng!" -ForegroundColor Yellow
wsl -d Ubuntu-Drone -- bash -lc 'cd /mnt/d/FPTDocuments/Semester_8/Drone/DroneSim/worlds && gz sim -r delivery_world.sdf'
