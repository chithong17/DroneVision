"""Giao tiếp TCP qua Wi-Fi (tùy chọn, dùng khi test không dây với ESP32 AP)."""

from __future__ import annotations

import socket
import time
from typing import Optional

from src.config_loader import FlightLinkConfig
from src.link.mock_link import DroneTelemetry, FlightLink
from src.link.protocol import encode_control_packet
from src.navigation.guidance import ControlCommand


class TcpFlightLink(FlightLink):
    def __init__(self, config: FlightLinkConfig) -> None:
        self._cfg = config
        self._sock: Optional[socket.socket] = None
        self._seq = 0
        self._last_send_ts = 0.0
        self._min_interval = 1.0 / max(config.send_rate_hz, 1.0)
        self._telemetry = DroneTelemetry(connected=False, altitude_m=0.0)

    def connect(self) -> None:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(2.0)
        sock.connect((self._cfg.tcp_host, self._cfg.tcp_port))
        sock.settimeout(0.05)
        self._sock = sock
        self._telemetry.connected = True

    def send_command(self, cmd: ControlCommand) -> None:
        if self._sock is None:
            return
        now = time.monotonic()
        if (now - self._last_send_ts) < self._min_interval:
            return
        self._last_send_ts = now

        packet = encode_control_packet(cmd, self._seq)
        self._seq = (self._seq + 1) & 0xFF
        try:
            self._sock.sendall(packet)
            self._telemetry.packets_sent += 1
            self._telemetry.last_packet_hex = packet.hex(" ").upper()
        except OSError:
            self._telemetry.connected = False

    def get_telemetry(self) -> DroneTelemetry:
        return self._telemetry

    def close(self) -> None:
        if self._sock is not None:
            try:
                self._sock.close()
            finally:
                self._sock = None
                self._telemetry.connected = False
