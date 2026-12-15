"""Interface FlightLink và bản MockLink chạy giả lập trên Laptop."""

from __future__ import annotations

import time
from abc import ABC, abstractmethod
from dataclasses import dataclass

from src.config_loader import FlightLinkConfig
from src.link.protocol import encode_control_packet
from src.navigation.guidance import FLAG_RELEASE_PAYLOAD, ControlCommand


@dataclass
class DroneTelemetry:
    connected: bool = True
    altitude_m: float = 1.5
    payload_released: bool = False
    packets_sent: int = 0
    last_packet_hex: str = ""


class FlightLink(ABC):
    @abstractmethod
    def connect(self) -> None:
        """Mở kết nối tới Flight Controller (ESP32)."""

    @abstractmethod
    def send_command(self, cmd: ControlCommand) -> None:
        """Gửi lệnh điều hướng."""

    @abstractmethod
    def get_telemetry(self) -> DroneTelemetry:
        """Đọc trạng thái hiện tại của drone."""

    @abstractmethod
    def close(self) -> None:
        """Đóng kết nối an toàn."""


class MockFlightLink(FlightLink):
    """Giả lập ESP32 trên Laptop để test trọn quy trình không cần phần cứng."""

    def __init__(self, config: FlightLinkConfig) -> None:
        self._cfg = config
        self._seq = 0
        self._last_send_ts = 0.0
        self._min_interval = 1.0 / max(config.send_rate_hz, 1.0)
        self._telemetry = DroneTelemetry(connected=True, altitude_m=1.5)

    def connect(self) -> None:
        self._telemetry.connected = True
        self._last_send_ts = time.monotonic()

    def send_command(self, cmd: ControlCommand) -> None:
        now = time.monotonic()
        dt = now - self._last_send_ts
        if dt < self._min_interval:
            return
        self._last_send_ts = now

        packet = encode_control_packet(cmd, self._seq)
        self._seq = (self._seq + 1) & 0xFF

        # Mô phỏng độ cao thay đổi nhẹ theo vz
        self._telemetry.altitude_m = max(
            0.0, min(5.0, self._telemetry.altitude_m + cmd.vz * dt * 0.6)
        )
        if cmd.flags & FLAG_RELEASE_PAYLOAD:
            self._telemetry.payload_released = True
        self._telemetry.packets_sent += 1
        self._telemetry.last_packet_hex = packet.hex(" ").upper()

    def get_telemetry(self) -> DroneTelemetry:
        return self._telemetry

    def close(self) -> None:
        self._telemetry.connected = False


def create_flight_link(config: FlightLinkConfig) -> FlightLink:
    backend = config.backend.lower().strip()
    if backend == "mock":
        return MockFlightLink(config)
    if backend == "serial":
        from src.link.serial_link import SerialFlightLink

        return SerialFlightLink(config)
    if backend == "tcp":
        from src.link.tcp_link import TcpFlightLink

        return TcpFlightLink(config)
    raise ValueError(f"FlightLink backend không hợp lệ: {config.backend!r}")
