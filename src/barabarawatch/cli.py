"""Command-line interface for BarabaraWatch-KE (`barabara`)."""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

import cv2
import numpy as np

from barabarawatch.capture.telemetry import (
    CsvTelemetryProvider,
    GpxTelemetryProvider,
    SrtTelemetryProvider,
    StaticRoadTelemetry,
    TelemetryProvider,
)
from barabarawatch.pipeline.runner import PipelineConfig, RoadSafetyPipeline
from barabarawatch.storage.ledger import IncidentLedger


def _build_telemetry(args: argparse.Namespace) -> TelemetryProvider:
    start_dt = datetime.fromisoformat(args.start_time) if args.start_time else None
    if args.gpx:
        return GpxTelemetryProvider(
            args.gpx, video_start_eat=start_dt, road_name=args.road, county=args.county
        )
    if args.csv:
        return CsvTelemetryProvider(
            args.csv, video_start_eat=start_dt, road_name=args.road, county=args.county
        )
    if args.srt:
        return SrtTelemetryProvider(
            args.srt, start_time_eat=start_dt, road_name=args.road, county=args.county
        )
    return StaticRoadTelemetry(
        latitude=args.lat,
        longitude=args.lon,
        road_name=args.road,
        county=args.county,
        start_time_eat=start_dt,
    )


def generate_synthetic_demo_video(output_path: Path, fps: int = 20, duration_sec: int = 36) -> Path:
    """Create a synthetic Kenyan 2-lane + footpath road video with a wrong-way vehicle."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    w, h = 640, 360
    writer = cv2.VideoWriter(
        str(output_path), cv2.VideoWriter_fourcc(*"mp4v"), float(fps), (w, h)
    )
    total_frames = fps * duration_sec
    try:
        for i in range(total_frames):
            # Asphalt road background
            frame = np.full((h, w, 3), (48, 52, 56), dtype=np.uint8)
            # Left pedestrian footpath (x: 0..100)
            cv2.rectangle(frame, (0, 120), (102, h), (110, 115, 118), -1)
            # Continuous yellow centerline at x=320
            cv2.line(frame, (320, 125), (320, h), (0, 215, 255), 4)
            # Horizon sky
            cv2.rectangle(frame, (0, 0), (w, 120), (185, 155, 120), -1)

            # Legal vehicle moving downward (dx=0, dy=+3) in left_bound_lane
            legal_y = 140 + ((i * 3) % 210)
            cv2.rectangle(frame, (180, legal_y), (235, legal_y + 38), (60, 190, 80), -1)

            # Wrong-way vehicle moving UPWARD (dx=0, dy=-3) in left_bound_lane starting at t=31s
            # This exercises the full 30-second rolling pre-event ring buffer!
            if i >= fps * 31:
                step = i - fps * 31
                wrong_y = max(130, 330 - step * 4)
                cv2.rectangle(frame, (220, wrong_y), (285, wrong_y + 42), (35, 65, 235), -1)

            writer.write(frame)
    finally:
        writer.release()
    return output_path


def _cmd_run(args: argparse.Namespace) -> int:
    telem = _build_telemetry(args)
    cfg = PipelineConfig(
        laws_path=Path(args.laws),
        zones_path=Path(args.zones),
        evidence_dir=Path(args.evidence_dir),
        db_path=Path(args.db),
        detector_backend=args.detector,
        yolo_weights=args.weights,
        detector_conf=args.conf,
        device=args.device,
        ram_checkpoint=Path(args.ram_checkpoint) if args.ram_checkpoint else None,
        pre_event_seconds=args.pre_seconds,
        post_event_seconds=args.post_seconds,
        redact_media=args.redact,
        max_frames=args.max_frames,
    )
    pipeline = RoadSafetyPipeline(config=cfg, telemetry=telem)
    summary = pipeline.process_video(args.video)
    print(f"Processed: {summary.source_video}")
    print(f"Frames: {summary.frames_processed} @ {summary.fps:.1f} FPS")
    print(f"Peak ring-buffer RAM: {summary.peak_buffer_mb:.2f} MB")
    print(f"Incidents captured: {summary.incidents_captured}")
    if summary.case_ids:
        print("Case IDs:", ", ".join(summary.case_ids))
    return 0


def _cmd_demo(args: argparse.Namespace) -> int:
    demo_video = Path("data/raw_videos/synthetic_nairobi_demo.mp4")
    print(f"Generating 36s synthetic Kenyan road test video at {demo_video} ...")
    generate_synthetic_demo_video(demo_video)
    cfg = PipelineConfig(
        laws_path=Path(args.laws),
        zones_path=Path(args.zones),
        evidence_dir=Path(args.evidence_dir),
        db_path=Path(args.db),
        detector_backend="motion",
        pre_event_seconds=30,
        post_event_seconds=3,
        redact_media=args.redact,
    )
    telem = StaticRoadTelemetry(
        latitude=-1.3046,
        longitude=36.8245,
        road_name="Mombasa Road near Nyayo Stadium (Synthetic Demo)",
        county="Nairobi",
    )
    pipeline = RoadSafetyPipeline(config=cfg, telemetry=telem)
    summary = pipeline.process_video(demo_video)
    print(f"Demo complete! Captured {summary.incidents_captured} incident(s): {summary.case_ids}")
    print(f"Peak 30s ring buffer memory: {summary.peak_buffer_mb:.2f} MB")
    print("Launch review UI: streamlit run app/dashboard.py")
    return 0


def _cmd_search(args: argparse.Namespace) -> int:
    ledger = IncidentLedger(args.db)
    results = ledger.search_plain_english(args.query)
    if not results:
        print(f"No incidents matching: {args.query!r}")
        return 0
    for rec in results:
        print(
            f"[{rec.case_id}] {rec.offence_code} | {rec.risk_level} ({rec.risk_score:.0f}) | "
            f"{rec.road_name} | {rec.event_time_eat}"
        )
        print(f"   Law: {rec.statute_sections}")
        print(f"   Desc: {rec.description}")
    return 0


def _cmd_hotspots(args: argparse.Namespace) -> int:
    ledger = IncidentLedger(args.db)
    clusters = ledger.get_hotspots()
    if not clusters:
        print("No incidents logged yet.")
        return 0
    for hs in clusters:
        print(
            f"{hs.cluster_id} | {hs.escalation_tier} | {hs.incident_count} incident(s) | "
            f"Avg Risk {hs.avg_risk_score} | {hs.road_name} ({hs.center_lat}, {hs.center_lon})"
        )
    return 0


def _cmd_inspect(args: argparse.Namespace) -> int:
    """Export YOLO weights to ONNX (if needed) and launch Lutz Roeder's Netron visualizer."""
    model_path = Path(args.model)
    if model_path.suffix.lower() == ".pt":
        from barabarawatch.models.detectors import UltralyticsYoloTracker

        print(f"Exporting {model_path} to ONNX for Netron inspection...")
        tracker = UltralyticsYoloTracker(weights=str(model_path))
        model_path = tracker.export_onnx(output_dir=Path("models/weights"))
        print(f"Exported ONNX model: {model_path}")

    netron_exe = shutil.which("netron")
    if netron_exe:
        print(f"Launching Netron on {model_path} ...")
        subprocess.run([netron_exe, str(model_path)], check=False)
        return 0

    try:
        import netron  # type: ignore[import-not-found]

        netron.start(str(model_path))
        return 0
    except ImportError:
        print(
            f"Model ready at {model_path}. Open it in your installed Netron desktop app "
            "(https://github.com/lutzroeder/netron) or install `pip install netron`."
        )
        return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="barabara",
        description="BarabaraWatch-KE: Kenya AI Road Safety Monitoring & Evidence Capture CLI",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_run = sub.add_parser("run", help="Process a YouTube/dashcam video file")
    p_run.add_argument("video", help="Path to MP4/video file")
    p_run.add_argument("--detector", choices=["yolo", "motion"], default="yolo")
    p_run.add_argument("--weights", default="yolo11n.pt", help="YOLO weights path or name")
    p_run.add_argument("--conf", type=float, default=0.30)
    p_run.add_argument("--device", default=None, help="cuda:0 or cpu (auto if omitted)")
    p_run.add_argument("--ram-checkpoint", default=None, help="Optional RAM++ checkpoint path")
    p_run.add_argument("--laws", default="config/kenya_laws.yaml")
    p_run.add_argument("--zones", default="config/sample_zones.yaml")
    p_run.add_argument("--evidence-dir", default="data/evidence")
    p_run.add_argument("--db", default="data/barabarawatch.db")
    p_run.add_argument("--pre-seconds", type=int, default=30, help="Pre-event seconds (30-60)")
    p_run.add_argument("--post-seconds", type=int, default=5, help="Post-event seconds")
    p_run.add_argument("--redact", action="store_true", help="Enable DPA 2019 blur redaction")
    p_run.add_argument("--max-frames", type=int, default=None)
    p_run.add_argument("--gpx", default=None, help="Android GPSLogger .gpx track")
    p_run.add_argument("--csv", default=None, help="Android GPS .csv track")
    p_run.add_argument("--srt", default=None, help="Dashcam/Android .srt GPS sidecar")
    p_run.add_argument("--start-time", default=None, help="ISO start timestamp (e.g. 2026-12-23T08:15:00+03:00)")
    p_run.add_argument("--road", default="Mombasa Road near Nyayo Stadium, Nairobi")
    p_run.add_argument("--county", default="Nairobi")
    p_run.add_argument("--lat", type=float, default=-1.3046)
    p_run.add_argument("--lon", type=float, default=36.8245)
    p_run.set_defaults(func=_cmd_run)

    p_demo = sub.add_parser("demo", help="Run a zero-download synthetic 36s end-to-end demo")
    p_demo.add_argument("--laws", default="config/kenya_laws.yaml")
    p_demo.add_argument("--zones", default="config/sample_zones.yaml")
    p_demo.add_argument("--evidence-dir", default="data/evidence")
    p_demo.add_argument("--db", default="data/barabarawatch.db")
    p_demo.add_argument("--redact", action="store_true")
    p_demo.set_defaults(func=_cmd_demo)

    p_search = sub.add_parser("search", help="Plain-English search over logged incidents")
    p_search.add_argument("query", help="Keywords (e.g. 'wrong_lane Mombasa')")
    p_search.add_argument("--db", default="data/barabarawatch.db")
    p_search.set_defaults(func=_cmd_search)

    p_hs = sub.add_parser("hotspots", help="List clustered Kenyan road hotspots")
    p_hs.add_argument("--db", default="data/barabarawatch.db")
    p_hs.set_defaults(func=_cmd_hotspots)

    p_ins = sub.add_parser("inspect", help="Export model to ONNX and open in Netron")
    p_ins.add_argument("model", nargs="?", default="yolo11n.pt", help="Path to .onnx or .pt model")
    p_ins.set_defaults(func=_cmd_inspect)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    sys.exit(main())
