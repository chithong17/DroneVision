# Chạy Autopilot giao hàng 5 tầng cho map atrium-five-floors.glb (chọn Tầng 1..5 trên http://localhost:8000)
$ErrorActionPreference = "Stop"
Write-Host "Đang khởi động Autopilot 5 Tầng cho atrium-five-floors.glb..." -ForegroundColor Cyan
Write-Host "Mở trình duyệt tại http://localhost:8000 để chọn giao Tầng 1 / 2 / 3 / 4 / 5 & điểm về!" -ForegroundColor Green
wsl -d Ubuntu-Drone -- bash -lc 'python3 /mnt/d/FPTDocuments/Semester_8/Drone/DroneSim/autopilot_gazebo.py --world atrium5'
