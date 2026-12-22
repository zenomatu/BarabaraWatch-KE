"""End-to-end tests for RoadSafetyPipeline, SQLite IncidentLedger, Search, and Hotspots."""

from pathlib import Path

from barabarawatch.cli import generate_synthetic_demo_video
from barabarawatch.pipeline.runner import PipelineConfig, RoadSafetyPipeline
from barabarawatch.storage.ledger import IncidentLedger, IncidentRecord

ROOT = Path(__file__).resolve().parents[1]


def test_end_to_end_pipeline_on_synthetic_kenyan_road(tmp_path: Path) -> None:
    video_path = tmp_path / "demo.mp4"
    # Short 8s synthetic video; trigger wrong-way vehicle at t=3s by customising quick clip
    generate_synthetic_demo_video(video_path, fps=10, duration_sec=35)

    cfg = PipelineConfig(
        laws_path=ROOT / "config" / "kenya_laws.yaml",
        zones_path=ROOT / "config" / "sample_zones.yaml",
        evidence_dir=tmp_path / "evidence",
        db_path=tmp_path / "ledger.db",
        detector_backend="motion",
        pre_event_seconds=30,
        post_event_seconds=2,
        redact_media=False,
    )
    pipeline = RoadSafetyPipeline(config=cfg)
    summary = pipeline.process_video(video_path)

    assert summary.frames_processed == 350
    assert summary.incidents_captured >= 1
    assert summary.peak_buffer_mb < 80.0

    # Verify DB record, plain-English search, manifest, keyframe, clip & SHA-256
    ledger = IncidentLedger(cfg.db_path)
    records = ledger.list_incidents()
    assert len(records) >= 1
    first = records[0]
    assert first.case_id.startswith("KE-NBO-")
    assert len(first.clip_sha256) == 64
    assert Path(first.clip_path).exists()
    assert Path(first.keyframe_path).exists()
    assert Path(first.manifest_path).exists()

    hits = ledger.search_plain_english("Mombasa wrong_lane")
    assert len(hits) >= 1


def test_hotspot_escalation_tiers(tmp_path: Path) -> None:
    ledger = IncidentLedger(tmp_path / "hotspots.db")
    for idx in range(6):
        cid = ledger.next_case_id("Nairobi", 2026)
        ledger.insert(
            IncidentRecord(
                case_id=cid,
                created_at_eat="2026-12-23T08:00:00+03:00",
                event_time_eat="2026-12-23T08:00:00+03:00",
                offence_code="PAVEMENT_OVERLAP",
                offence_name="Overlapping / Driving on Pavement",
                statute_sections="Section 45A",
                vehicle_class="bus",
                road_name="Mombasa Road near Nyayo Stadium",
                county="Nairobi",
                latitude=-1.3046 + idx * 0.0001,  # Within ~50m cluster
                longitude=36.8245,
                risk_score=82.0,
                risk_level="CRITICAL",
                risk_explanation={"score": 82.0},
                scene_tags=["bus", "pavement"],
                description="Matatu overlapping footpath",
                status="VERIFIED",
                clip_path="clip.mp4",
                redacted_clip_path=None,
                keyframe_path="kf.jpg",
                manifest_path="manifest.json",
                clip_sha256="abc",
            )
        )

    hotspots = ledger.get_hotspots(radius_m=500.0, tier2_threshold=5)
    assert len(hotspots) == 1
    assert hotspots[0].incident_count == 6
    assert hotspots[0].escalation_tier == "TIER_2_BLACKSPOT"
    assert hotspots[0].top_offence == "PAVEMENT_OVERLAP"
