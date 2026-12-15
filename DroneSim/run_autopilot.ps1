# Chạy bộ não tự hành Gazebo <-> DronePi (tự bay né cột đỏ/hộp vàng, hạ cánh thả hàng ID 0, bay về Home ID 1)
$ErrorActionPreference = "Stop"
Write-Host "Đang khởi động Gazebo Autopilot (Radar LiDAR + ArUco + Web Monitor :8000)..." -ForegroundColor Cyan
Write-Host "Hãy đảm bảo bạn đã mở Gazebo bằng .\run_gazebo.ps1 trước!" -ForegroundColor Yellow
wsl -d Ubuntu-Drone -- bash -lc 'python3 /mnt/d/FPTDocuments/Semester_8/Drone/DroneSim/autopilot_gazebo.py'
