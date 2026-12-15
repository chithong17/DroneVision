# Mở map 3D 5 tầng (atrium-five-floors.glb) trong Gazebo Harmonic
$ErrorActionPreference = "Stop"
$wslDir = (wsl -d Ubuntu-Drone -- wslpath -a ($PSScriptRoot -replace "\\","/")).Trim()
Write-Host "Đang mở map 5 tầng trong Gazebo Harmonic..." -ForegroundColor Cyan
wsl -d Ubuntu-Drone -- bash -lc "cd '$wslDir/worlds' && gz sim -r fpt_atrium_5floors.sdf"

