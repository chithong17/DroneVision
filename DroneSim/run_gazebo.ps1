# Mở Gazebo Harmonic với delivery_world.sdf (chép texture ArUco từ DronePi nếu chưa có)
$ErrorActionPreference = "Stop"
$wslDir = (wsl -d Ubuntu-Drone -- wslpath -a ($PSScriptRoot -replace "\\","/")).Trim()
$texDir = Join-Path $PSScriptRoot "worlds\textures"
New-Item -ItemType Directory -Force -Path $texDir | Out-Null
Copy-Item (Join-Path $PSScriptRoot "..\DronePi\assets\aruco\aruco_id0_delivery.png") "$texDir\" -Force
Copy-Item (Join-Path $PSScriptRoot "..\DronePi\assets\aruco\aruco_id1_home.png") "$texDir\" -Force
wsl -d Ubuntu-Drone -- bash -lc "cd '$wslDir/worlds' && gz sim -r delivery_world.sdf"

