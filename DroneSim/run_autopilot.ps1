# Autopilot Gazebo cho delivery_world (mở Gazebo bằng run_gazebo.ps1 trước)
$ErrorActionPreference = "Stop"
$wslDir = (wsl -d Ubuntu-Drone -- wslpath -a ($PSScriptRoot -replace "\\","/")).Trim()
wsl -d Ubuntu-Drone -- bash -lc "python3 '$wslDir/autopilot_gazebo.py'"

