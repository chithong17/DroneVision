"""Giao tiếp UART thật giữa Raspberry Pi (/dev/serial0) và ESP32."""

from __future__ import annotations

import time
from typing import Optional

import serial

from src.config_loader import FlightLinkConfig
from src.link.mock_link import DroneTelemetry, FlightLink
from src.link.protocol import encode_control_packet
from src.navigation.guidance import ControlCommand


class SerialFlightLink(FlightLink):
    def __init__(self, config: FlightLinkConfig) -> None:
        self._cfg = config
        self._ser: Optional[serial.Serial] = None
        self._seq = 0
        self._last_send_ts = 0.0
        self._min_interval = 1.0 / max(config.send_rate_hz, 1.0)
        self._telemetry = DroneTelemetry(connected=False, altitude_m=0.0)

    def connect(self) -> None:
        self._ser = serial.Serial(
            port=self._cfg.serial_port,
            baudrate=self._cfg.serial_baud,
            timeout=0.05,
            write_timeout=0.05,
        )
        self._telemetry.connected = True

    def send_command(self, cmd: ControlCommand) -> None:
        if self._ser is None or not self._ser.is_open:
            return
        now = time.monotonic()
        if (now - self._last_send_ts) < self._min_interval:
            return
        self._last_send_ts = now

        packet = encode_control_packet(cmd, self._seq)
        self._seq = (self._seq + 1) & 0xFF
        self._ser.write(packet)
        self._telemetry.packets_sent += 1
        self._telemetry.last_packet_hex = packet.hex(" ").upper()

    def get_telemetry(self) -> DroneTelemetry:
        return self._telemetry

    def close(self) -> None:
        if self._ser is not None:
            try:
                self._ser.close()
            finally:
                self._ser = None
                self._telemetry.connected = False
