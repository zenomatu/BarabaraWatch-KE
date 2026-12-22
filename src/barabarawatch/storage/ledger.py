"""SQLite civic incident ledger with Keystone-inspired plain-English search & hotspots."""

from __future__ import annotations

import json
import math
import sqlite3
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from barabarawatch.capture.telemetry import eat_now


def haversine_meters(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Great-circle distance in meters between two WGS84 GPS coordinates."""
    r = 6_371_000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.atan2(math.sqrt(a), math.sqrt(max(0.0, 1.0 - a)))


@dataclass
class IncidentRecord:
    case_id: str
    created_at_eat: str
    event_time_eat: str
    offence_code: str
    offence_name: str
    statute_sections: str
    vehicle_class: str
    road_name: str
    county: str
    latitude: float
    longitude: float
    risk_score: float
    risk_level: str
    risk_explanation: dict[str, Any]
    scene_tags: list[str]
    description: str
    status: str
    clip_path: str
    redacted_clip_path: str | None
    keyframe_path: str
    manifest_path: str
    clip_sha256: str
    reviewer_notes: str = ""


@dataclass
class HotspotCluster:
    cluster_id: str
    road_name: str
    county: str
    center_lat: float
    center_lon: float
    incident_count: int
    top_offence: str
    avg_risk_score: float
    escalation_tier: str  # TIER_1_LOGGED | TIER_2_BLACKSPOT | TIER_3_SYSTEMIC
    case_ids: list[str]


class IncidentLedger:
    """Persistent SQLite store for verified road violations and plain-English event search."""

    COUNTY_CODES = {
        "nairobi": "NBO",
        "mombasa": "MSA",
        "kisumu": "KSM",
        "nakuru": "NKR",
        "kiambu": "KBU",
        "eldoret": "ELD",
        "uasin gishu": "UGN",
    }

    def __init__(self, db_path: Path | str = "data/barabarawatch.db") -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        return conn

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS incidents (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    case_id TEXT UNIQUE NOT NULL,
                    created_at_eat TEXT NOT NULL,
                    event_time_eat TEXT NOT NULL,
                    offence_code TEXT NOT NULL,
                    offence_name TEXT NOT NULL,
                    statute_sections TEXT NOT NULL,
                    vehicle_class TEXT NOT NULL,
                    road_name TEXT NOT NULL,
                    county TEXT NOT NULL,
                    latitude REAL NOT NULL,
                    longitude REAL NOT NULL,
                    risk_score REAL NOT NULL,
                    risk_level TEXT NOT NULL,
                    risk_explanation_json TEXT NOT NULL,
                    scene_tags_json TEXT NOT NULL,
                    description TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'PENDING_REVIEW',
                    clip_path TEXT NOT NULL,
                    redacted_clip_path TEXT,
                    keyframe_path TEXT NOT NULL,
                    manifest_path TEXT NOT NULL,
                    clip_sha256 TEXT NOT NULL DEFAULT '',
                    reviewer_notes TEXT NOT NULL DEFAULT ''
                );

                CREATE INDEX IF NOT EXISTS idx_incidents_offence ON incidents(offence_code);
                CREATE INDEX IF NOT EXISTS idx_incidents_status ON incidents(status);
                """
            )

    def next_case_id(self, county: str = "Nairobi", year: int | None = None) -> str:
        """Allocate sequential persistent Kenyan Case ID (e.g., KE-NBO-2026-0001)."""
        yr = year or eat_now().year
        ccode = self.COUNTY_CODES.get(county.strip().lower(), "KEN")
        prefix = f"KE-{ccode}-{yr}-"
        with self._connect() as conn:
            row = conn.execute(
                "SELECT COUNT(*) AS cnt FROM incidents WHERE case_id LIKE ?",
                (f"{prefix}%",),
            ).fetchone()
            seq = int(row["cnt"]) + 1
        return f"{prefix}{seq:04d}"

    def insert(self, rec: IncidentRecord) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO incidents (
                    case_id, created_at_eat, event_time_eat, offence_code, offence_name,
                    statute_sections, vehicle_class, road_name, county, latitude, longitude,
                    risk_score, risk_level, risk_explanation_json, scene_tags_json,
                    description, status, clip_path, redacted_clip_path, keyframe_path,
                    manifest_path, clip_sha256, reviewer_notes
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    rec.case_id,
                    rec.created_at_eat,
                    rec.event_time_eat,
                    rec.offence_code,
                    rec.offence_name,
                    rec.statute_sections,
                    rec.vehicle_class,
                    rec.road_name,
                    rec.county,
                    rec.latitude,
                    rec.longitude,
                    rec.risk_score,
                    rec.risk_level,
                    json.dumps(rec.risk_explanation),
                    json.dumps(rec.scene_tags),
                    rec.description,
                    rec.status,
                    rec.clip_path,
                    rec.redacted_clip_path,
                    rec.keyframe_path,
                    rec.manifest_path,
                    rec.clip_sha256,
                    rec.reviewer_notes,
                ),
            )

    def update_artifact_hashes(
        self,
        case_id: str,
        clip_sha256: str,
        redacted_clip_path: str | None = None,
    ) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                UPDATE incidents
                SET clip_sha256 = ?, redacted_clip_path = COALESCE(?, redacted_clip_path)
                WHERE case_id = ?
                """,
                (clip_sha256, redacted_clip_path, case_id),
            )

    def update_status(self, case_id: str, status: str, reviewer_notes: str = "") -> None:
        with self._connect() as conn:
            conn.execute(
                "UPDATE incidents SET status = ?, reviewer_notes = ? WHERE case_id = ?",
                (status, reviewer_notes, case_id),
            )

    @staticmethod
    def _row_to_record(row: sqlite3.Row) -> IncidentRecord:
        return IncidentRecord(
            case_id=row["case_id"],
            created_at_eat=row["created_at_eat"],
            event_time_eat=row["event_time_eat"],
            offence_code=row["offence_code"],
            offence_name=row["offence_name"],
            statute_sections=row["statute_sections"],
            vehicle_class=row["vehicle_class"],
            road_name=row["road_name"],
            county=row["county"],
            latitude=float(row["latitude"]),
            longitude=float(row["longitude"]),
            risk_score=float(row["risk_score"]),
            risk_level=row["risk_level"],
            risk_explanation=json.loads(row["risk_explanation_json"]),
            scene_tags=json.loads(row["scene_tags_json"]),
            description=row["description"],
            status=row["status"],
            clip_path=row["clip_path"],
            redacted_clip_path=row["redacted_clip_path"],
            keyframe_path=row["keyframe_path"],
            manifest_path=row["manifest_path"],
            clip_sha256=row["clip_sha256"],
            reviewer_notes=row["reviewer_notes"],
        )

    def list_incidents(
        self,
        status: str | None = None,
        limit: int = 200,
    ) -> list[IncidentRecord]:
        with self._connect() as conn:
            if status:
                rows = conn.execute(
                    "SELECT * FROM incidents WHERE status = ? ORDER BY id DESC LIMIT ?",
                    (status, limit),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM incidents ORDER BY id DESC LIMIT ?",
                    (limit,),
                ).fetchall()
        return [self._row_to_record(r) for r in rows]

    def search_plain_english(self, query: str, limit: int = 50) -> list[IncidentRecord]:
        """Keystone-inspired plain-English search across road, tags, vehicle, law, and description."""
        tokens = [t.strip().lower() for t in query.split() if t.strip()]
        all_rows = self.list_incidents(limit=1000)
        if not tokens:
            return all_rows[:limit]

        scored: list[tuple[int, IncidentRecord]] = []
        for rec in all_rows:
            haystack = " ".join(
                [
                    rec.case_id,
                    rec.offence_code,
                    rec.offence_name,
                    rec.statute_sections,
                    rec.vehicle_class,
                    rec.road_name,
                    rec.county,
                    rec.risk_level,
                    rec.description,
                    " ".join(rec.scene_tags),
                    rec.reviewer_notes,
                ]
            ).lower()
            hits = sum(1 for tok in tokens if tok in haystack)
            if hits == len(tokens):
                scored.append((hits, rec))
        return [r for _, r in scored[:limit]]

    def count_nearby(self, latitude: float, longitude: float, radius_m: float = 500.0) -> int:
        """Count existing non-rejected incidents within `radius_m` meters."""
        count = 0
        for rec in self.list_incidents(limit=1000):
            if rec.status == "REJECTED":
                continue
            if haversine_meters(latitude, longitude, rec.latitude, rec.longitude) <= radius_m:
                count += 1
        return count

    def get_hotspots(
        self,
        radius_m: float = 500.0,
        tier2_threshold: int = 5,
        tier3_threshold: int = 20,
        include_pending: bool = True,
    ) -> list[HotspotCluster]:
        """Group geo-proximate violations into Kenyan road blackspot clusters."""
        records = [
            r
            for r in self.list_incidents(limit=2000)
            if r.status != "REJECTED" and (include_pending or r.status != "PENDING_REVIEW")
        ]
        clusters: list[list[IncidentRecord]] = []

        for rec in records:
            placed = False
            for grp in clusters:
                lat_c = sum(x.latitude for x in grp) / len(grp)
                lon_c = sum(x.longitude for x in grp) / len(grp)
                if haversine_meters(rec.latitude, rec.longitude, lat_c, lon_c) <= radius_m:
                    grp.append(rec)
                    placed = True
                    break
            if not placed:
                clusters.append([rec])

        results: list[HotspotCluster] = []
        for idx, grp in enumerate(sorted(clusters, key=len, reverse=True), start=1):
            cnt = len(grp)
            if cnt >= tier3_threshold:
                tier = "TIER_3_SYSTEMIC"
            elif cnt >= tier2_threshold:
                tier = "TIER_2_BLACKSPOT"
            else:
                tier = "TIER_1_LOGGED"

            offence_counts: dict[str, int] = {}
            for r in grp:
                offence_counts[r.offence_code] = offence_counts.get(r.offence_code, 0) + 1
            top_offence = max(offence_counts, key=offence_counts.get)  # type: ignore[arg-type]

            results.append(
                HotspotCluster(
                    cluster_id=f"HS-{idx:03d}",
                    road_name=grp[0].road_name,
                    county=grp[0].county,
                    center_lat=round(sum(x.latitude for x in grp) / cnt, 6),
                    center_lon=round(sum(x.longitude for x in grp) / cnt, 6),
                    incident_count=cnt,
                    top_offence=top_offence,
                    avg_risk_score=round(sum(x.risk_score for x in grp) / cnt, 1),
                    escalation_tier=tier,
                    case_ids=[x.case_id for x in grp],
                )
            )
        return results
