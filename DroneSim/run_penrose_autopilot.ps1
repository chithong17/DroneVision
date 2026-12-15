# Chạy bộ não giao hàng ĐA TẦNG (Tầng 1 -> Tầng 4) cho Sảnh Penrose ĐH FPT
$ErrorActionPreference = "Stop"
Write-Host "Đang khởi động FPT Penrose Multi-Floor Autopilot..." -ForegroundColor Cyan
Write-Host "Mở trình duyệt tại http://localhost:8000 để CHỌN TẦNG GIAO HÀNG & ĐIỂM QUAY VỀ!" -ForegroundColor Green
wsl -d Ubuntu-Drone -- bash -lc 'python3 /mnt/d/FPTDocuments/Semester_8/Drone/DroneSim/autopilot_gazebo.py'
