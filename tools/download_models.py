"""Tải các model/asset nặng (không nằm trong git) về đúng thư mục.

Chạy từ gốc repo:  python tools/download_models.py
Chỉ dùng thư viện chuẩn Python, không cần cài thêm gì.
"""

from __future__ import annotations

import shutil
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RELEASE = "https://github.com/chithong17/DroneVision/releases/download/models-v1"

# (đích, url)
FILES = [
    (
        ROOT / "DronePi/models/yolo11n.pt",
        "https://github.com/ultralytics/assets/releases/download/v8.3.0/yolo11n.pt",
    ),
    (ROOT / "DronePi/models/midas_v21_small_256.onnx", f"{RELEASE}/midas_v21_small_256.onnx"),
    (
        ROOT / "DronePi/exports/exports/atrium-five-floors.glb",
        f"{RELEASE}/atrium-five-floors.glb",
    ),
]
# MiDaS dùng chung cho cả DronePi và DroneSim
COPIES = [
    (
        ROOT / "DronePi/models/midas_v21_small_256.onnx",
        ROOT / "DroneSim/models/midas_v21_small_256.onnx",
    ),
]


def download(url: str, dest: Path) -> bool:
    if dest.exists() and dest.stat().st_size > 0:
        print(f"[bỏ qua] đã có {dest.relative_to(ROOT)}")
        return True
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(dest.suffix + ".part")
    print(f"[tải]    {dest.relative_to(ROOT)}\n         {url}")
    try:
        with urllib.request.urlopen(url, timeout=60) as resp, open(tmp, "wb") as out:
            shutil.copyfileobj(resp, out)
        tmp.replace(dest)
        return True
    except Exception as exc:  # noqa: BLE001
        tmp.unlink(missing_ok=True)
        print(f"[LỖI]    {exc}")
        return False


def main() -> int:
    ok = all([download(url, dest) for dest, url in FILES])
    for src, dst in COPIES:
        if src.exists() and not dst.exists():
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src, dst)
            print(f"[chép]   {dst.relative_to(ROOT)}")
    print("Xong." if ok else "Có file tải lỗi, xem log ở trên.")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
