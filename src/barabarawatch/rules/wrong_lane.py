"""Wrong-lane, time-restricted lane, pavement overlapping, and solid-line rule engine.

Implements Phase 1 Kenya Traffic Act (Cap. 403) Starter Detections:
- WRONG_LANE_ONCOMING (Cap. 403, Sec. 52 / 47 / 49)
- WRONG_LANE_TIME_RESTRICTED ("wrong lane at the wrong time", Cap. 403, Sec. 52)
- PAVEMENT_OVERLAP (overlapping on footpaths/shoulders, Cap. 403, Sec. 45A)
- SOLID_LINE_CROSSING (crossing continuous yellow/white lines, Cap. 403, Sec. 52)
"""

from __future__ import annotations

from collections import defaultdict, deque
from dataclasses import dataclass, field
from datetime import datetime, time
from pathlib import Path
from typing import Literal

import cv2
import numpy as np
import yaml
from pydantic import BaseModel, Field

from barabarawatch.capture.telemetry import TelemetryPoint, to_eat
from barabarawatch.rules.law_catalog import KenyaLawCatalog, OffenceDefinition


class TimeWindow(BaseModel):
    """Active EAT wall-clock schedule window (HH:MM - HH:MM)."""

    start: str
    end: str

    def is_active(self, dt_eat: datetime) -> bool:
        sh, sm = map(int, self.start.split(":"))
        eh, em = map(int, self.end.split(":"))
        t_start = time(sh, sm)
        t_end = time(eh, em)
        t_cur = to_eat(dt_eat).time()
        if t_start <= t_end:
            return t_start <= t_cur <= t_end
        # Overnight window (e.g. 22:00 - 05:00)
        return t_cur >= t_start or t_cur <= t_end


class ZoneConfig(BaseModel):
    """Normalized polygon zone configuration."""

    id: str
    name: str
    zone_type: Literal["directional_lane", "time_restricted_lane", "pavement_forbidden"]
    offence_code: str
    polygon: list[tuple[float, float]]
    allowed_direction: tuple[float, float] | None = None
    restricted_time_windows: list[TimeWindow] = Field(default_factory=list)
    min_dwell_seconds: float = 1.0

    def pixel_polygon(self, width: int, height: int) -> np.ndarray:
        pts = [
            [int(round(x * width)), int(round(y * height))]
            for x, y in self.polygon
        ]
        return np.array(pts, dtype=np.int32)


class SolidLineConfig(BaseModel):
    """Continuous solid yellow/white line divider in normalized coordinates."""

    id: str
    name: str
    offence_code: str = "SOLID_LINE_CROSSING"
    p1: tuple[float, float]
    p2: tuple[float, float]


class RuleParams(BaseModel):
    min_consecutive_frames: int = 6
    direction_cosine_threshold: float = -0.45
    min_speed_px_per_frame: float = 1.5
    track_cooldown_seconds: float = 45.0
    pre_event_seconds: int = 30
    post_event_seconds: int = 5


class LocationDefaults(BaseModel):
    road_name: str = "Nairobi Road Corridor"
    county: str = "Nairobi"
    latitude: float = -1.2921
    longitude: float = 36.8219


class CameraZonePlan(BaseModel):
    camera_id: str = "default-cam"
    location: LocationDefaults = Field(default_factory=LocationDefaults)
    rules: RuleParams = Field(default_factory=RuleParams)
    zones: list[ZoneConfig] = Field(default_factory=list)
    solid_lines: list[SolidLineConfig] = Field(default_factory=list)


def load_zone_config(path: Path | str) -> CameraZonePlan:
    raw = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    return CameraZonePlan.model_validate(raw)


@dataclass(slots=True)
class TrackedVehicle:
    """Standardized tracked road-user input consumed by the rule engine."""

    track_id: int
    class_name: str
    confidence: float
    bbox_xyxy: tuple[float, float, float, float]

    @property
    def bottom_center(self) -> tuple[float, float]:
        x1, _, x2, y2 = self.bbox_xyxy
        return ((x1 + x2) * 0.5, y2)


@dataclass
class ViolationEvent:
    """Structured violation output emitted when a Kenya traffic rule triggers."""

    offence: OffenceDefinition
    track_id: int
    vehicle_class: str
    confidence: float
    bbox_xyxy: tuple[float, float, float, float]
    zone_id: str
    zone_name: str
    video_timestamp_sec: float
    frame_index: int
    telemetry: TelemetryPoint
    metrics: dict[str, float] = field(default_factory=dict)
    description: str = ""


def _segments_intersect(
    a1: tuple[float, float],
    a2: tuple[float, float],
    b1: tuple[float, float],
    b2: tuple[float, float],
) -> bool:
    """Return True if 2D line segments a1-a2 and b1-b2 properly cross."""

    def ccw(p: tuple[float, float], q: tuple[float, float], r: tuple[float, float]) -> float:
        return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])

    d1 = ccw(a1, a2, b1)
    d2 = ccw(a1, a2, b2)
    d3 = ccw(b1, b2, a1)
    d4 = ccw(b1, b2, a2)
    return ((d1 > 0 and d2 < 0) or (d1 < 0 and d2 > 0)) and (
        (d3 > 0 and d4 < 0) or (d3 < 0 and d4 > 0)
    )


class WrongLaneRuleEngine:
    """Evaluates vehicle tracks against Kenya lane geometry, schedules, and footpaths."""

    VEHICLE_CLASSES = {"car", "bus", "truck", "motorcycle", "van", "matatu", "vehicle"}

    def __init__(
        self,
        zone_plan: CameraZonePlan,
        law_catalog: KenyaLawCatalog,
        history_len: int = 12,
    ) -> None:
        self.zone_plan = zone_plan
        self.law_catalog = law_catalog
        self.history_len = history_len

        self._track_history: dict[int, deque[tuple[float, float, float]]] = defaultdict(
            lambda: deque(maxlen=history_len)
        )
        # (track_id, zone_id) -> consecutive frames violating
        self._violation_streaks: dict[tuple[int, str], int] = defaultdict(int)
        # (track_id, zone_id) -> first entry video_ts for dwell checks
        self._dwell_start: dict[tuple[int, str], float] = {}
        # (track_id, offence_code) -> last trigger video_ts for cooldown deduplication
        self._last_alert_ts: dict[tuple[int, str], float] = {}

    def _can_emit(self, track_id: int, offence_code: str, video_ts: float) -> bool:
        key = (track_id, offence_code)
        last = self._last_alert_ts.get(key)
        if last is not None and (video_ts - last) < self.zone_plan.rules.track_cooldown_seconds:
            return False
        self._last_alert_ts[key] = video_ts
        return True

    def _compute_motion(
        self, track_id: int
    ) -> tuple[float, float, float]:
        """Return smoothed (dx, dy, speed_px_per_frame) for a track."""
        hist = self._track_history[track_id]
        if len(hist) < 2:
            return 0.0, 0.0, 0.0
        x0, y0, _ = hist[0]
        x1, y1, _ = hist[-1]
        steps = len(hist) - 1
        dx = (x1 - x0) / steps
        dy = (y1 - y0) / steps
        speed = float(np.hypot(dx, dy))
        return dx, dy, speed

    def update(
        self,
        tracks: list[TrackedVehicle],
        frame_width: int,
        frame_height: int,
        video_timestamp_sec: float,
        frame_index: int,
        telemetry: TelemetryPoint,
    ) -> list[ViolationEvent]:
        """Evaluate all tracked vehicles on the current frame and emit new violations."""
        events: list[ViolationEvent] = []
        rules = self.zone_plan.rules

        for trk in tracks:
            if trk.class_name.lower() not in self.VEHICLE_CLASSES:
                continue

            cx, cy = trk.bottom_center
            hist = self._track_history[trk.track_id]
            prev_pt = (hist[-1][0], hist[-1][1]) if hist else None
            hist.append((cx, cy, video_timestamp_sec))
            dx, dy, speed_px = self._compute_motion(trk.track_id)

            # 1. Evaluate polygon zones
            for zone in self.zone_plan.zones:
                poly = zone.pixel_polygon(frame_width, frame_height)
                inside = cv2.pointPolygonTest(poly, (float(cx), float(cy)), False) >= 0
                streak_key = (trk.track_id, zone.id)

                if not inside:
                    self._violation_streaks[streak_key] = 0
                    self._dwell_start.pop(streak_key, None)
                    continue

                if zone.zone_type == "directional_lane" and zone.allowed_direction is not None:
                    if speed_px < rules.min_speed_px_per_frame:
                        continue
                    ux, uy = zone.allowed_direction
                    u_norm = float(np.hypot(ux, uy))
                    if u_norm == 0:
                        continue
                    cos_sim = (dx * ux + dy * uy) / (speed_px * u_norm)
                    if cos_sim < rules.direction_cosine_threshold:
                        self._violation_streaks[streak_key] += 1
                    else:
                        self._violation_streaks[streak_key] = 0

                    if self._violation_streaks[streak_key] >= rules.min_consecutive_frames:
                        if self._can_emit(trk.track_id, zone.offence_code, video_timestamp_sec):
                            offence = self.law_catalog.get(zone.offence_code)
                            events.append(
                                ViolationEvent(
                                    offence=offence,
                                    track_id=trk.track_id,
                                    vehicle_class=trk.class_name,
                                    confidence=trk.confidence,
                                    bbox_xyxy=trk.bbox_xyxy,
                                    zone_id=zone.id,
                                    zone_name=zone.name,
                                    video_timestamp_sec=video_timestamp_sec,
                                    frame_index=frame_index,
                                    telemetry=telemetry,
                                    metrics={
                                        "direction_cosine": round(cos_sim, 3),
                                        "speed_px_per_frame": round(speed_px, 2),
                                        "consecutive_frames": float(
                                            self._violation_streaks[streak_key]
                                        ),
                                    },
                                    description=(
                                        f"{trk.class_name.title()} (Track #{trk.track_id}) detected "
                                        f"travelling against legal flow in {zone.name} on "
                                        f"{telemetry.road_name}."
                                    ),
                                )
                            )

                elif zone.zone_type == "time_restricted_lane":
                    active_now = any(
                        w.is_active(telemetry.timestamp_eat)
                        for w in zone.restricted_time_windows
                    )
                    if not active_now:
                        self._violation_streaks[streak_key] = 0
                        continue

                    if speed_px >= rules.min_speed_px_per_frame:
                        self._violation_streaks[streak_key] += 1
                    if self._violation_streaks[streak_key] >= rules.min_consecutive_frames:
                        if self._can_emit(trk.track_id, zone.offence_code, video_timestamp_sec):
                            offence = self.law_catalog.get(zone.offence_code)
                            events.append(
                                ViolationEvent(
                                    offence=offence,
                                    track_id=trk.track_id,
                                    vehicle_class=trk.class_name,
                                    confidence=trk.confidence,
                                    bbox_xyxy=trk.bbox_xyxy,
                                    zone_id=zone.id,
                                    zone_name=zone.name,
                                    video_timestamp_sec=video_timestamp_sec,
                                    frame_index=frame_index,
                                    telemetry=telemetry,
                                    metrics={
                                        "speed_px_per_frame": round(speed_px, 2),
                                        "consecutive_frames": float(
                                            self._violation_streaks[streak_key]
                                        ),
                                        "restricted_window_active": 1.0,
                                    },
                                    description=(
                                        f"{trk.class_name.title()} (Track #{trk.track_id}) entered "
                                        f"time-restricted lane '{zone.name}' during active restriction "
                                        f"hours ({telemetry.timestamp_eat.strftime('%H:%M EAT')})."
                                    ),
                                )
                            )

                elif zone.zone_type == "pavement_forbidden":
                    start_ts = self._dwell_start.setdefault(streak_key, video_timestamp_sec)
                    dwell = video_timestamp_sec - start_ts
                    self._violation_streaks[streak_key] += 1
                    if (
                        dwell >= zone.min_dwell_seconds
                        and self._violation_streaks[streak_key] >= max(2, rules.min_consecutive_frames // 2)
                    ):
                        if self._can_emit(trk.track_id, zone.offence_code, video_timestamp_sec):
                            offence = self.law_catalog.get(zone.offence_code)
                            events.append(
                                ViolationEvent(
                                    offence=offence,
                                    track_id=trk.track_id,
                                    vehicle_class=trk.class_name,
                                    confidence=trk.confidence,
                                    bbox_xyxy=trk.bbox_xyxy,
                                    zone_id=zone.id,
                                    zone_name=zone.name,
                                    video_timestamp_sec=video_timestamp_sec,
                                    frame_index=frame_index,
                                    telemetry=telemetry,
                                    metrics={
                                        "dwell_seconds": round(dwell, 2),
                                        "speed_px_per_frame": round(speed_px, 2),
                                    },
                                    description=(
                                        f"{trk.class_name.title()} (Track #{trk.track_id}) overlapped "
                                        f"onto pedestrian walkway/shoulder '{zone.name}' for "
                                        f"{dwell:.1f}s on {telemetry.road_name}."
                                    ),
                                )
                            )

            # 2. Evaluate continuous solid line crossings
            if prev_pt is not None and speed_px >= rules.min_speed_px_per_frame:
                cur_pt = (cx, cy)
                for line in self.zone_plan.solid_lines:
                    lp1 = (line.p1[0] * frame_width, line.p1[1] * frame_height)
                    lp2 = (line.p2[0] * frame_width, line.p2[1] * frame_height)
                    if _segments_intersect(prev_pt, cur_pt, lp1, lp2):
                        if self._can_emit(trk.track_id, line.offence_code, video_timestamp_sec):
                            offence = self.law_catalog.get(line.offence_code)
                            events.append(
                                ViolationEvent(
                                    offence=offence,
                                    track_id=trk.track_id,
                                    vehicle_class=trk.class_name,
                                    confidence=trk.confidence,
                                    bbox_xyxy=trk.bbox_xyxy,
                                    zone_id=line.id,
                                    zone_name=line.name,
                                    video_timestamp_sec=video_timestamp_sec,
                                    frame_index=frame_index,
                                    telemetry=telemetry,
                                    metrics={"speed_px_per_frame": round(speed_px, 2)},
                                    description=(
                                        f"{trk.class_name.title()} (Track #{trk.track_id}) crossed "
                                        f"continuous solid line '{line.name}' on {telemetry.road_name}."
                                    ),
                                )
                            )

        return events

    def draw_zones(self, frame: np.ndarray) -> np.ndarray:
        """Render semi-transparent lane/footpath polygons and flow arrows onto a frame."""
        overlay = frame.copy()
        h, w = frame.shape[:2]

        colors = {
            "directional_lane": (60, 180, 75),       # Green
            "time_restricted_lane": (0, 165, 255),   # Amber
            "pavement_forbidden": (0, 60, 230),      # Red
        }

        for zone in self.zone_plan.zones:
            poly = zone.pixel_polygon(w, h)
            color = colors.get(zone.zone_type, (200, 200, 200))
            cv2.fillPoly(overlay, [poly], color)
            cv2.polylines(frame, [poly], isClosed=True, color=color, thickness=2)

            centroid = poly.mean(axis=0).astype(int)
            cv2.putText(
                frame,
                zone.id,
                (int(centroid[0]) - 40, int(centroid[1])),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.5,
                (255, 255, 255),
                2,
                cv2.LINE_AA,
            )
            if zone.allowed_direction is not None:
                ux, uy = zone.allowed_direction
                norm = max(1e-6, float(np.hypot(ux, uy)))
                end = (
                    int(centroid[0] + (ux / norm) * 45),
                    int(centroid[1] + (uy / norm) * 45),
                )
                cv2.arrowedLine(
                    frame,
                    (int(centroid[0]), int(centroid[1])),
                    end,
                    (255, 255, 255),
                    2,
                    tipLength=0.35,
                )

        for line in self.zone_plan.solid_lines:
            p1 = (int(line.p1[0] * w), int(line.p1[1] * h))
            p2 = (int(line.p2[0] * w), int(line.p2[1] * h))
            cv2.line(frame, p1, p2, (0, 255, 255), 3)

        return cv2.addWeighted(overlay, 0.22, frame, 0.78, 0)
