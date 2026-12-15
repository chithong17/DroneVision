"""Giao thức đóng gói nhị phân gọn nhẹ giữa Raspberry Pi <-> ESP32 (có CRC16 & Sequence).

Định dạng khung tin (16 byte cố định):
  Byte 0..1 : Header 0xAA, 0x55
  Byte 2    : Packet Type (0x01 = ControlCommand)
  Byte 3    : Sequence (0..255)
  Byte 4..5 : vx       (int16, scale * 1000, phạm vi -1000..+1000)
  Byte 6..7 : vy       (int16, scale * 1000)
  Byte 8..9 : vz       (int16, scale * 1000)
  Byte 10..11: yaw_rate (int16, scale * 1000)
  Byte 12   : flags    (uint8: bit0=heartbeat, bit1=release_payload, bit2=land, bit7=estop)
  Byte 13   : reserved (0x00)
  Byte 14..15: CRC16-CCITT (big-endian/little-endian thống nhất little-endian '<H')
"""

from __future__ import annotations

import struct
from dataclasses import dataclass

from src.navigation.guidance import ControlCommand

HEADER = b"\xAA\x55"
PACKET_TYPE_CONTROL = 0x01
PACKET_SIZE = 16
_BODY_STRUCT = struct.Struct("<BBhhhhBB")  # type, seq, vx, vy, vz, yaw, flags, reserved


def crc16_ccitt(data: bytes) -> int:
    """Tính CRC16-CCITT (poly 0x1021, init 0xFFFF) — rất dễ cài lại trên ESP32 C++."""
    crc = 0xFFFF
    for byte in data:
        crc ^= byte << 8
        for _ in range(8):
            if crc & 0x8000:
                crc = ((crc << 1) ^ 0x1021) & 0xFFFF
            else:
                crc = (crc << 1) & 0xFFFF
    return crc


def _to_i16(val: float) -> int:
    scaled = int(round(max(-1.0, min(1.0, val)) * 1000.0))
    return max(-32768, min(32767, scaled))


@dataclass
class DecodedPacket:
    packet_type: int
    seq: int
    command: ControlCommand


def encode_control_packet(cmd: ControlCommand, seq: int) -> bytes:
    body = _BODY_STRUCT.pack(
        PACKET_TYPE_CONTROL,
        seq & 0xFF,
        _to_i16(cmd.vx),
        _to_i16(cmd.vy),
        _to_i16(cmd.vz),
        _to_i16(cmd.yaw_rate),
        cmd.flags & 0xFF,
        0,
    )
    frame_without_crc = HEADER + body
    crc = crc16_ccitt(frame_without_crc)
    return frame_without_crc + struct.pack("<H", crc)


def decode_control_packet(raw: bytes) -> DecodedPacket:
    if len(raw) != PACKET_SIZE:
        raise ValueError(f"Độ dài gói tin sai: {len(raw)} != {PACKET_SIZE}")
    if raw[:2] != HEADER:
        raise ValueError("Header gói tin không khớp 0xAA 0x55")

    expected_crc = crc16_ccitt(raw[:-2])
    (actual_crc,) = struct.unpack("<H", raw[-2:])
    if expected_crc != actual_crc:
        raise ValueError(f"CRC không khớp: nhận 0x{actual_crc:04X}, mong đợi 0x{expected_crc:04X}")

    ptype, seq, vx_i, vy_i, vz_i, yaw_i, flags, _ = _BODY_STRUCT.unpack(raw[2:-2])
    cmd = ControlCommand(
        vx=vx_i / 1000.0,
        vy=vy_i / 1000.0,
        vz=vz_i / 1000.0,
        yaw_rate=yaw_i / 1000.0,
        flags=flags,
    )
    return DecodedPacket(packet_type=ptype, seq=seq, command=cmd)
