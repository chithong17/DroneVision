# Autopilot giao hàng đa tầng (Tầng 1 -> 4) cho Sảnh Penrose ĐH FPT
$ErrorActionPreference = "Stop"
$wslDir = (wsl -d Ubuntu-Drone -- wslpath -a ($PSScriptRoot -replace "\\","/")).Trim()
Write-Host "Mở http://localhost:8000 để chọn tầng giao hàng và điểm về." -ForegroundColor Green
wsl -d Ubuntu-Drone -- bash -lc "python3 '$wslDir/autopilot_gazebo.py'"

