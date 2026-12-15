# Mở mô phỏng 3D Sảnh Penrose ĐH FPT (4 tầng)
$ErrorActionPreference = "Stop"
$wslDir = (wsl -d Ubuntu-Drone -- wslpath -a ($PSScriptRoot -replace "\\","/")).Trim()
Write-Host "Đang mở Sảnh Penrose ĐH FPT (4 tầng) trong Gazebo Harmonic..." -ForegroundColor Cyan
wsl -d Ubuntu-Drone -- bash -lc "cd '$wslDir/worlds' && gz sim -r fpt_penrose.sdf"

