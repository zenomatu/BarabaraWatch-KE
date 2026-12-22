"""Tests for memory-safe 30-60s RollingClipBuffer."""

from pathlib import Path

import cv2
import numpy as np

from barabarawatch.capture.ring_buffer import RollingClipBuffer


def _synthetic_frame(idx: int, w: int = 320, h: int = 180) -> np.ndarray:
    img = np.full((h, w, 3), (40, 45, 50), dtype=np.uint8)
    cv2.putText(img, f"F{idx}", (20, 90), cv2.FONT_HERSHEY_SIMPLEX, 1.0, (255, 255, 255), 2)
    return img


def test_ring_buffer_30s_window_and_post_event_export(tmp_path: Path) -> None:
    fps = 5.0  # Lightweight FPS for fast test over 45 simulated seconds
    buf = RollingClipBuffer(max_duration_seconds=60.0, fps=fps, jpeg_quality=80)

    out_clip = tmp_path / "incident_30s.mp4"
    exported: list[Path] = []

    # Push 45 seconds of frames (0.0s .. 44.8s)
    for i in range(int(45 * fps)):
        ts = i / fps
        frame = _synthetic_frame(i)
        done = buf.push(frame, timestamp_sec=ts, frame_index=i, telemetry_summary=f"t={ts:.1f}s")
        exported.extend(done)
        if i == int(35 * fps):
            buf.schedule_export(
                case_id="KE-NBO-2026-0001",
                trigger_timestamp_sec=ts,
                output_path=out_clip,
                pre_seconds=30.0,
                post_seconds=5.0,
            )

    assert out_clip in exported
    assert out_clip.exists()
    assert buf.memory_usage_mb < 25.0

    # Verify exported clip spans roughly 35s (30s pre + 5s post)
    cap = cv2.VideoCapture(str(out_clip))
    try:
        frame_count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    finally:
        cap.release()
    assert 165 <= frame_count <= 185


def test_ring_buffer_evicts_frames_older_than_60s() -> None:
    buf = RollingClipBuffer(max_duration_seconds=60.0, fps=2.0)
    for i in range(180):  # 90 seconds
        buf.push(_synthetic_frame(i), timestamp_sec=i * 0.5, frame_index=i)

    assert 59.0 <= buf.duration_seconds <= 60.5
    assert buf.memory_usage_mb < 15.0
