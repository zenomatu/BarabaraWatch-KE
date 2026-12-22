"""GPS and Kenya East Africa Time (EAT, UTC+3) telemetry providers.

Supports:
1. StaticRoadTelemetry: Fixed coordinates & road label for YouTube test clips / fixed cameras.
2. GpxTelemetryProvider: Standard GPX logs recorded by Android apps (e.g., GPSLogger, OsmAnd).
3. CsvTelemetryProvider: Simple CSV logs (timestamp, lat, lon, speed_kmh) from Android apps.
4. SrtTelemetryProvider: Dashcam / Android Droid Dashcam SRT GPS subtitle sidecar files.
"""

from __future__ import annotations

import csv
import re
import xml.etree.ElementTree as ET
from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path

try:
    from zoneinfo import ZoneInfo

    EAT_TZ = ZoneInfo("Africa/Nairobi")
except Exception:  # pragma: no cover - fallback when tzdata is absent
    EAT_TZ = timezone(timedelta(hours=3), name="EAT")


def eat_now() -> datetime:
    """Return current timezone-aware datetime in East Africa Time (Africa/Nairobi)."""
    return datetime.now(tz=EAT_TZ)


def to_eat(dt: datetime) -> datetime:
    """Convert any datetime (naive treated as UTC) into East Africa Time."""
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=UTC)
    return dt.astimezone(EAT_TZ)


def _parse_iso_timestamp(value: str) -> datetime:
    text = value.strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    dt = datetime.fromisoformat(text)
    return to_eat(dt)


@dataclass(slots=True)
class TelemetryPoint:
    """Location and timestamp snapshot attached to a video frame or incident."""

    timestamp_eat: datetime
    latitude: float
    longitude: float
    road_name: str = "Unknown Road, Kenya"
    county: str = "Kenya"
    speed_kmh: float | None = None
    source: str = "static"

    def format_hud_line(self) -> str:
        ts = self.timestamp_eat.strftime("%Y-%m-%d %H:%M:%S EAT")
        spd = f" | {self.speed_kmh:.1f} km/h" if self.speed_kmh is not None else ""
        return f"{ts} | {self.latitude:.5f}, {self.longitude:.5f}{spd} | {self.road_name}"

    def to_dict(self) -> dict[str, object]:
        return {
            "timestamp_eat": self.timestamp_eat.isoformat(),
            "latitude": self.latitude,
            "longitude": self.longitude,
            "road_name": self.road_name,
            "county": self.county,
            "speed_kmh": self.speed_kmh,
            "source": self.source,
        }


class TelemetryProvider(ABC):
    """Abstract provider returning GPS & EAT timestamp for a video offset in seconds."""

    @abstractmethod
    def get_at_offset(self, video_offset_sec: float) -> TelemetryPoint:
        """Return telemetry synced to `video_offset_sec` from the start of the clip."""


class StaticRoadTelemetry(TelemetryProvider):
    """Fixed location telemetry ideal for YouTube test clips or stationary roadside cameras."""

    def __init__(
        self,
        latitude: float = -1.2921,
        longitude: float = 36.8219,
        road_name: str = "Nairobi Test Corridor",
        county: str = "Nairobi",
        start_time_eat: datetime | None = None,
    ) -> None:
        self.latitude = float(latitude)
        self.longitude = float(longitude)
        self.road_name = road_name
        self.county = county
        self.start_time_eat = to_eat(start_time_eat) if start_time_eat else eat_now()

    def get_at_offset(self, video_offset_sec: float) -> TelemetryPoint:
        ts = self.start_time_eat + timedelta(seconds=float(video_offset_sec))
        return TelemetryPoint(
            timestamp_eat=ts,
            latitude=self.latitude,
            longitude=self.longitude,
            road_name=self.road_name,
            county=self.county,
            speed_kmh=None,
            source="static",
        )


class _TrackIndexedTelemetry(TelemetryProvider):
    """Base class for timestamp-indexed GPS tracks (GPX, CSV, SRT)."""

    def __init__(
        self,
        points: list[TelemetryPoint],
        video_start_eat: datetime | None = None,
        road_name: str = "Kenya Road (Android GPS)",
        county: str = "Kenya",
    ) -> None:
        if not points:
            raise ValueError("GPS track contains zero valid points")
        self._points = sorted(points, key=lambda p: p.timestamp_eat)
        self.video_start_eat = (
            to_eat(video_start_eat)
            if video_start_eat is not None
            else self._points[0].timestamp_eat
        )
        self.road_name = road_name
        self.county = county

    @property
    def point_count(self) -> int:
        return len(self._points)

    def get_at_offset(self, video_offset_sec: float) -> TelemetryPoint:
        target_ts = self.video_start_eat + timedelta(seconds=float(video_offset_sec))
        # Binary-like nearest search (tracks are small enough for fast linear/bisect)
        best = min(
            self._points,
            key=lambda p: abs((p.timestamp_eat - target_ts).total_seconds()),
        )
        return TelemetryPoint(
            timestamp_eat=target_ts,
            latitude=best.latitude,
            longitude=best.longitude,
            road_name=best.road_name or self.road_name,
            county=best.county or self.county,
            speed_kmh=best.speed_kmh,
            source=best.source,
        )


class GpxTelemetryProvider(_TrackIndexedTelemetry):
    """Parses standard .gpx files from Android GPSLogger, OsmAnd, or handheld GPS."""

    def __init__(
        self,
        gpx_path: Path | str,
        video_start_eat: datetime | None = None,
        road_name: str = "Kenya Road (Android GPX)",
        county: str = "Kenya",
    ) -> None:
        path = Path(gpx_path)
        tree = ET.parse(path)
        root = tree.getroot()
        points: list[TelemetryPoint] = []

        for elem in root.iter():
            if elem.tag.endswith("trkpt"):
                lat = float(elem.attrib["lat"])
                lon = float(elem.attrib["lon"])
                ts: datetime | None = None
                speed_kmh: float | None = None
                for child in elem:
                    tag = child.tag.split("}")[-1].lower()
                    if tag == "time" and child.text:
                        ts = _parse_iso_timestamp(child.text)
                    elif tag == "speed" and child.text:
                        # GPX speed is typically m/s
                        speed_kmh = float(child.text) * 3.6
                if ts is not None:
                    points.append(
                        TelemetryPoint(
                            timestamp_eat=ts,
                            latitude=lat,
                            longitude=lon,
                            road_name=road_name,
                            county=county,
                            speed_kmh=speed_kmh,
                            source="android_gpx",
                        )
                    )

        super().__init__(
            points=points,
            video_start_eat=video_start_eat,
            road_name=road_name,
            county=county,
        )


class CsvTelemetryProvider(_TrackIndexedTelemetry):
    """Parses CSV GPS logs exported by Android GPSLogger or Phyphox."""

    def __init__(
        self,
        csv_path: Path | str,
        video_start_eat: datetime | None = None,
        road_name: str = "Kenya Road (Android CSV)",
        county: str = "Kenya",
    ) -> None:
        path = Path(csv_path)
        points: list[TelemetryPoint] = []
        with path.open("r", encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            for row in reader:
                norm = {k.strip().lower(): (v.strip() if v else "") for k, v in row.items() if k}
                ts_raw = norm.get("time") or norm.get("timestamp") or norm.get("date time")
                lat_raw = norm.get("lat") or norm.get("latitude")
                lon_raw = norm.get("lon") or norm.get("lng") or norm.get("longitude")
                if not (ts_raw and lat_raw and lon_raw):
                    continue
                spd_raw = norm.get("speed_kmh") or norm.get("speed")
                speed_kmh = float(spd_raw) if spd_raw else None
                points.append(
                    TelemetryPoint(
                        timestamp_eat=_parse_iso_timestamp(ts_raw),
                        latitude=float(lat_raw),
                        longitude=float(lon_raw),
                        road_name=road_name,
                        county=county,
                        speed_kmh=speed_kmh,
                        source="android_csv",
                    )
                )

        super().__init__(
            points=points,
            video_start_eat=video_start_eat,
            road_name=road_name,
            county=county,
        )


class SrtTelemetryProvider(TelemetryProvider):
    """Parses dashcam / Android Droid Dashcam .srt GPS sidecar files."""

    _TIME_RE = re.compile(
        r"(\d{2}):(\d{2}):(\d{2})[,.](\d{3})\s*-->\s*(\d{2}):(\d{2}):(\d{2})[,.](\d{3})"
    )
    _COORD_RE = re.compile(r"(-?\d{1,2}\.\d{3,})\s*[,\s]\s*(-?\d{1,3}\.\d{3,})")
    _SPEED_RE = re.compile(r"(\d+(?:\.\d+)?)\s*km/h", re.IGNORECASE)

    def __init__(
        self,
        srt_path: Path | str,
        start_time_eat: datetime | None = None,
        road_name: str = "Kenya Road (Dashcam SRT)",
        county: str = "Kenya",
    ) -> None:
        self.start_time_eat = to_eat(start_time_eat) if start_time_eat else eat_now()
        self.road_name = road_name
        self.county = county
        self._entries: list[tuple[float, float, float, float | None]] = []

        raw = Path(srt_path).read_text(encoding="utf-8-sig")
        for block in re.split(r"\r?\n\r?\n", raw.strip()):
            tmatch = self._TIME_RE.search(block)
            cmatch = self._COORD_RE.search(block)
            if not (tmatch and cmatch):
                continue
            h, m, s, ms = map(int, tmatch.groups()[:4])
            offset_sec = h * 3600 + m * 60 + s + ms / 1000.0
            lat, lon = float(cmatch.group(1)), float(cmatch.group(2))
            smatch = self._SPEED_RE.search(block)
            spd = float(smatch.group(1)) if smatch else None
            self._entries.append((offset_sec, lat, lon, spd))

        if not self._entries:
            raise ValueError(f"No valid GPS entries found in SRT file: {srt_path}")

    def get_at_offset(self, video_offset_sec: float) -> TelemetryPoint:
        _, lat, lon, spd = min(
            self._entries, key=lambda e: abs(e[0] - float(video_offset_sec))
        )
        return TelemetryPoint(
            timestamp_eat=self.start_time_eat + timedelta(seconds=float(video_offset_sec)),
            latitude=lat,
            longitude=lon,
            road_name=self.road_name,
            county=self.county,
            speed_kmh=spd,
            source="dashcam_srt",
        )
