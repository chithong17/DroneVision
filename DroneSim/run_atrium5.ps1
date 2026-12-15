# Mở map 3D thật của team (atrium-five-floors.glb — 5 tầng có sẵn người nhận hàng) trong Gazebo Harmonic
$ErrorActionPreference = "Stop"
Write-Host "Đang mở map 5 tầng (atrium-five-floors.glb) trong Gazebo Harmonic..." -ForegroundColor Cyan
wsl -d Ubuntu-Drone -- bash -lc 'cd /mnt/d/FPTDocuments/Semester_8/Drone/DroneSim/worlds && gz sim -r fpt_atrium_5floors.sdf'
