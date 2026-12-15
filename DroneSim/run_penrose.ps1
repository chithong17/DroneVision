# Mở mô phỏng 3D Sảnh Penrose ĐH FPT (4 tầng + sàn sao Penrose + thang máy kính + 7 bãi đáp)
$ErrorActionPreference = "Stop"
Write-Host "Đang mở Sảnh Penrose ĐH FPT (4 tầng) trong Gazebo Harmonic..." -ForegroundColor Cyan
wsl -d Ubuntu-Drone -- bash -lc 'cd /mnt/d/FPTDocuments/Semester_8/Drone/DroneSim/worlds && gz sim -r fpt_penrose.sdf'
