"""Tests for Kenya EAT clock and Android GPX/CSV/SRT telemetry providers."""

from datetime import UTC, datetime
from pathlib import Path

from barabarawatch.capture.telemetry import (
    CsvTelemetryProvider,
    GpxTelemetryProvider,
    SrtTelemetryProvider,
    StaticRoadTelemetry,
    to_eat,
)


def test_static_telemetry_converts_utc_to_eat() -> None:
    utc_start = datetime(2026, 12, 23, 5, 0, 0, tzinfo=UTC)
    provider = StaticRoadTelemetry(
        latitude=-1.3046,
        longitude=36.8245,
        road_name="Mombasa Road",
        county="Nairobi",
        start_time_eat=utc_start,
    )
    pt = provider.get_at_offset(30.0)
    assert pt.timestamp_eat.hour == 8  # UTC+3 = 08:00:30 EAT
    assert pt.timestamp_eat.second == 30
    assert "EAT" in pt.format_hud_line()


def test_android_gpx_telemetry_parsing(tmp_path: Path) -> None:
    gpx = tmp_path / "android_gpslogger.gpx"
    gpx.write_text(
        """<?xml version="1.0" encoding="UTF-8"?>
<gpx version="1.1" creator="GPSLogger for Android" xmlns="http://www.topografix.com/GPX/1/1">
  <trk><trkseg>
    <trkpt lat="-1.3040" lon="36.8240"><time>2026-12-23T05:00:00Z</time><speed>10.0</speed></trkpt>
    <trkpt lat="-1.3055" lon="36.8260"><time>2026-12-23T05:00:20Z</time><speed>15.0</speed></trkpt>
  </trkseg></trk>
</gpx>
""",
        encoding="utf-8",
    )
    provider = GpxTelemetryProvider(gpx, road_name="Mombasa Road")
    assert provider.point_count == 2
    pt = provider.get_at_offset(18.0)
    assert abs(pt.latitude - (-1.3055)) < 1e-5
    assert pt.speed_kmh is not None and abs(pt.speed_kmh - 54.0) < 0.5
    assert pt.source == "android_gpx"


def test_android_csv_and_dashcam_srt_telemetry(tmp_path: Path) -> None:
    csv_file = tmp_path / "gps.csv"
    csv_file.write_text(
        "time,lat,lon,speed_kmh\n"
        "2026-12-23T08:00:00+03:00,-1.2647,36.8019,42.5\n"
        "2026-12-23T08:00:15+03:00,-1.2660,36.8030,48.0\n",
        encoding="utf-8",
    )
    csv_prov = CsvTelemetryProvider(csv_file, road_name="Waiyaki Way")
    p_csv = csv_prov.get_at_offset(14.0)
    assert abs(p_csv.latitude - (-1.2660)) < 1e-5
    assert p_csv.speed_kmh == 48.0

    srt_file = tmp_path / "dashcam.srt"
    srt_file.write_text(
        "1\n00:00:00,000 --> 00:00:05,000\n-1.2921, 36.8219 35.0 km/h\n\n"
        "2\n00:00:05,000 --> 00:00:10,000\n-1.2935, 36.8231 52.5 km/h\n",
        encoding="utf-8",
    )
    srt_prov = SrtTelemetryProvider(srt_file, start_time_eat=to_eat(datetime(2026, 12, 23, 5, 0, 0)))
    p_srt = srt_prov.get_at_offset(6.0)
    assert abs(p_srt.longitude - 36.8231) < 1e-5
    assert p_srt.speed_kmh == 52.5
