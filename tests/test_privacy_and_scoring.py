"""Tests for DPA 2019 privacy redactor, SHA-256 hashing, and InterpretML-ready risk scorer."""

from datetime import datetime, timedelta, timezone
from pathlib import Path

import cv2
import numpy as np

from barabarawatch.evidence.packager import compute_file_sha256
from barabarawatch.evidence.redactor import PrivacyRedactor, RedactionConfig
from barabarawatch.scoring.explainer import ExplainableRiskScorer

EAT = timezone(timedelta(hours=3))


def test_redaction_off_by_default_and_blurs_when_enabled() -> None:
    # Create a high-frequency checkerboard ROI to verify blur measurably lowers sharpness
    img = np.zeros((200, 200, 3), dtype=np.uint8)
    for r in range(60, 140):
        for c in range(60, 140):
            img[r, c] = 255 if ((r // 4 + c // 4) % 2 == 0) else 0

    roi_box = [(60.0, 60.0, 140.0, 140.0)]

    # Default Phase 1 testing mode: OFF
    red_off = PrivacyRedactor(RedactionConfig(enabled=False))
    unchanged = red_off.redact_frame(img, extra_boxes_xyxy=roi_box)
    assert np.array_equal(img, unchanged)

    # Media-sharing mode: ON -> Laplacian variance drops sharply inside ROI
    red_on = PrivacyRedactor(RedactionConfig(enabled=True, blur_faces=False, blur_plate_regions=True))
    blurred = red_on.redact_frame(img, extra_boxes_xyxy=roi_box)

    orig_sharpness = cv2.Laplacian(img[65:135, 65:135], cv2.CV_64F).var()
    blur_sharpness = cv2.Laplacian(blurred[65:135, 65:135], cv2.CV_64F).var()
    assert blur_sharpness < orig_sharpness * 0.1


def test_explainable_risk_scorer_contributions() -> None:
    scorer = ExplainableRiskScorer()
    low_case = scorer.score_event(
        offence_base_severity=0.55,
        vehicle_class="car",
        timestamp_eat=datetime(2026, 12, 23, 13, 0, 0, tzinfo=EAT),
        nearby_incident_count=0,
    )
    high_case = scorer.score_event(
        offence_base_severity=0.90,
        vehicle_class="bus",
        timestamp_eat=datetime(2026, 12, 23, 18, 15, 0, tzinfo=EAT),  # Rush hour
        metrics={"dwell_seconds": 3.0, "speed_px_per_frame": 6.0},
        nearby_incident_count=4,
        scene_tags=["pedestrian", "night_or_low_light"],
    )

    assert high_case.score > low_case.score
    assert high_case.level == "CRITICAL"
    assert high_case.contributions["vehicle_class_impact"] > low_case.contributions["vehicle_class_impact"]
    assert high_case.contributions["nairobi_peak_hour"] > 0
    assert high_case.contributions["repeat_hotspot_history"] > 0


def test_sha256_hash_deterministic(tmp_path: Path) -> None:
    p = tmp_path / "clip.bin"
    p.write_bytes(b"barabarawatch-evidence-bytes")
    h1 = compute_file_sha256(p)
    h2 = compute_file_sha256(p)
    assert h1 == h2 and len(h1) == 64
