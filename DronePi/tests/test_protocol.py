"""Unit tests cho giao thức nhị phân Pi <-> ESP32 (đóng gói, giải mã, CRC16)."""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.link.protocol import (
    PACKET_SIZE,
    decode_control_packet,
    encode_control_packet,
)
from src.navigation.guidance import FLAG_HEARTBEAT, FLAG_RELEASE_PAYLOAD, ControlCommand


def test_encode_decode_roundtrip():
    cmd = ControlCommand(
        vx=0.456,
        vy=-0.321,
        vz=-0.25,
        yaw_rate=0.125,
        flags=FLAG_HEARTBEAT | FLAG_RELEASE_PAYLOAD,
    )
    raw = encode_control_packet(cmd, seq=42)
    assert len(raw) == PACKET_SIZE

    decoded = decode_control_packet(raw)
    assert decoded.seq == 42
    assert decoded.command.vx == pytest.approx(0.456, abs=0.001)
    assert decoded.command.vy == pytest.approx(-0.321, abs=0.001)
    assert decoded.command.vz == pytest.approx(-0.25, abs=0.001)
    assert decoded.command.yaw_rate == pytest.approx(0.125, abs=0.001)
    assert decoded.command.flags == (FLAG_HEARTBEAT | FLAG_RELEASE_PAYLOAD)


def test_corrupted_byte_fails_crc():
    raw = bytearray(encode_control_packet(ControlCommand(vx=0.2), seq=7))
    raw[5] ^= 0x01  # Đảo 1 bit giả lập nhiễu đường truyền UART
    with pytest.raises(ValueError, match="CRC"):
        decode_control_packet(bytes(raw))
