"""Video ring-buffer capture and GPS/time telemetry providers."""

from .ring_buffer import BufferedFrame, RollingClipBuffer
from .telemetry import (
    CsvTelemetryProvider,
    GpxTelemetryProvider,
    SrtTelemetryProvider,
    StaticRoadTelemetry,
    TelemetryPoint,
    TelemetryProvider,
    eat_now,
    to_eat,
)

__all__ = [
    "BufferedFrame",
    "RollingClipBuffer",
    "TelemetryPoint",
    "TelemetryProvider",
    "StaticRoadTelemetry",
    "GpxTelemetryProvider",
    "CsvTelemetryProvider",
    "SrtTelemetryProvider",
    "eat_now",
    "to_eat",
]
