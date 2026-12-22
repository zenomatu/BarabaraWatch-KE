"""Tests for Kenya Traffic Act (Cap. 403) WrongLaneRuleEngine."""

from datetime import datetime, timedelta, timezone
from pathlib import Path

from barabarawatch.capture.telemetry import TelemetryPoint
from barabarawatch.rules.law_catalog import KenyaLawCatalog
from barabarawatch.rules.wrong_lane import TrackedVehicle, WrongLaneRuleEngine, load_zone_config

ROOT = Path(__file__).resolve().parents[1]
EAT = timezone(timedelta(hours=3))


def _make_engine() -> WrongLaneRuleEngine:
    laws = KenyaLawCatalog.from_yaml(ROOT / "config" / "kenya_laws.yaml")
    zones = load_zone_config(ROOT / "config" / "sample_zones.yaml")
    return WrongLaneRuleEngine(zone_plan=zones, law_catalog=laws)


def _telem(hour_eat: int = 8, minute: int = 0) -> TelemetryPoint:
    return TelemetryPoint(
        timestamp_eat=datetime(2026, 12, 23, hour_eat, minute, 0, tzinfo=EAT),
        latitude=-1.3046,
        longitude=36.8245,
        road_name="Mombasa Road",
        county="Nairobi",
    )


def test_legal_flow_triggers_no_violation() -> None:
    engine = _make_engine()
    # left_bound_lane allows (0, +1) -> moving downward
    for i in range(15):
        y2 = 400 + i * 10
        trk = TrackedVehicle(track_id=1, class_name="car", confidence=0.9, bbox_xyxy=(250, y2 - 40, 320, y2))
        events = engine.update([trk], 1000, 1000, i * 0.1, i, _telem(11, 0))
        assert events == []


def test_wrong_way_vehicle_triggers_cap403_and_deduplicates() -> None:
    engine = _make_engine()
    all_events = []
    # Move UPWARD (dy < 0) inside left_bound_lane where allowed_direction is (0, +1)
    for i in range(20):
        y2 = 900 - i * 12
        trk = TrackedVehicle(track_id=7, class_name="bus", confidence=0.92, bbox_xyxy=(260, y2 - 50, 340, y2))
        all_events.extend(engine.update([trk], 1000, 1000, i * 0.1, i, _telem(11, 0)))

    assert len(all_events) == 1  # Cooldown prevents duplicate alerts for track #7
    assert all_events[0].offence.code == "WRONG_LANE_ONCOMING"
    assert "Section 52" in all_events[0].offence.sections


def test_time_restricted_lane_respects_eat_schedule() -> None:
    # Outside peak window (12:00 EAT): should NOT trigger
    engine_offpeak = _make_engine()
    offpeak_events = []
    for i in range(12):
        y2 = 850 - i * 10
        trk = TrackedVehicle(track_id=3, class_name="car", confidence=0.9, bbox_xyxy=(600, y2 - 40, 680, y2))
        offpeak_events.extend(engine_offpeak.update([trk], 1000, 1000, i * 0.1, i, _telem(12, 0)))
    assert offpeak_events == []

    # Inside peak window (08:00 EAT): SHOULD trigger WRONG_LANE_TIME_RESTRICTED
    engine_peak = _make_engine()
    peak_events = []
    for i in range(12):
        y2 = 850 - i * 10
        trk = TrackedVehicle(track_id=3, class_name="car", confidence=0.9, bbox_xyxy=(600, y2 - 40, 680, y2))
        peak_events.extend(engine_peak.update([trk], 1000, 1000, i * 0.1, i, _telem(8, 0)))
    assert len(peak_events) == 1
    assert peak_events[0].offence.code == "WRONG_LANE_TIME_RESTRICTED"


def test_pavement_overlapping_triggers_section_45a() -> None:
    engine = _make_engine()
    events = []
    # Vehicle stays on left pedestrian footpath (x ~ 50/1000) for > 1.0s
    for i in range(16):
        y2 = 500 + i * 8
        trk = TrackedVehicle(track_id=12, class_name="motorcycle", confidence=0.88, bbox_xyxy=(25, y2 - 30, 75, y2))
        events.extend(engine.update([trk], 1000, 1000, i * 0.15, i, _telem(14, 0)))

    assert any(e.offence.code == "PAVEMENT_OVERLAP" for e in events)
    pavement_ev = next(e for e in events if e.offence.code == "PAVEMENT_OVERLAP")
    assert "45A" in pavement_ev.offence.sections


def test_continuous_solid_line_crossing() -> None:
    engine = _make_engine()
    events = []
    # Cross x = 500 centerline at y = 600
    xs = [460, 480, 495, 515, 535]
    for i, x in enumerate(xs):
        trk = TrackedVehicle(track_id=21, class_name="car", confidence=0.9, bbox_xyxy=(x - 20, 560, x + 20, 600))
        events.extend(engine.update([trk], 1000, 1000, i * 0.1, i, _telem(14, 0)))

    assert any(e.offence.code == "SOLID_LINE_CROSSING" for e in events)
