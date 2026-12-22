"""End-to-end BarabaraWatch-KE video analysis and evidence capture pipeline."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import cv2

from barabarawatch.capture.ring_buffer import RollingClipBuffer
from barabarawatch.capture.telemetry import StaticRoadTelemetry, TelemetryProvider, eat_now
from barabarawatch.evidence.packager import EvidencePackager, PackagedEvidence
from barabarawatch.evidence.redactor import RedactionConfig
from barabarawatch.models.base import BaseDetectorTracker, BaseSceneTagger
from barabarawatch.models.detectors import create_detector
from barabarawatch.models.ram_tagger import RAMPlusSceneTagger
from barabarawatch.rules.law_catalog import KenyaLawCatalog
from barabarawatch.rules.wrong_lane import CameraZonePlan, ViolationEvent, WrongLaneRuleEngine
from barabarawatch.scoring.explainer import ExplainableRiskScorer, RiskExplanation
from barabarawatch.storage.ledger import IncidentLedger, IncidentRecord


@dataclass
class PipelineConfig:
    """Configuration options for running BarabaraWatch-KE over a video stream."""

    laws_path: Path = Path("config/kenya_laws.yaml")
    zones_path: Path = Path("config/sample_zones.yaml")
    evidence_dir: Path = Path("data/evidence")
    db_path: Path = Path("data/barabarawatch.db")
    detector_backend: str = "yolo"  # 'yolo' or 'motion'
    yolo_weights: str = "yolo11n.pt"
    detector_conf: float = 0.30
    device: str | None = None
    ram_checkpoint: Path | None = None
    pre_event_seconds: int = 30  # 30s to 60s rolling pre-event capture
    post_event_seconds: int = 5
    buffer_max_seconds: int = 65
    redact_media: bool = False   # Off by default during Phase 1 local concept testing
    draw_zones_on_buffer: bool = True
    max_frames: int | None = None


@dataclass
class PipelineSummary:
    """Metrics returned after processing a video file."""

    source_video: str
    frames_processed: int
    fps: float
    incidents_captured: int
    case_ids: list[str] = field(default_factory=list)
    peak_buffer_mb: float = 0.0


@dataclass
class _PendingRecordFinalize:
    pkg: PackagedEvidence
    event: ViolationEvent
    risk: RiskExplanation
    scene_tags: list[str]
    pre_seconds: int
    post_seconds: int


class RoadSafetyPipeline:
    """Orchestrates ring buffer, telemetry, AI perception, law engine, and ledger."""

    def __init__(
        self,
        config: PipelineConfig,
        detector: BaseDetectorTracker | None = None,
        scene_tagger: BaseSceneTagger | None = None,
        telemetry: TelemetryProvider | None = None,
    ) -> None:
        self.config = config
        self.law_catalog = KenyaLawCatalog.from_yaml(config.laws_path)
        self.zone_plan: CameraZonePlan = self._load_zones(config.zones_path)
        self.detector = detector or create_detector(
            backend=config.detector_backend,
            weights=config.yolo_weights,
            conf=config.detector_conf,
            device=config.device,
        )
        self.scene_tagger = scene_tagger or RAMPlusSceneTagger(
            checkpoint_path=config.ram_checkpoint
        )
        self.telemetry = telemetry or StaticRoadTelemetry(
            latitude=self.zone_plan.location.latitude,
            longitude=self.zone_plan.location.longitude,
            road_name=self.zone_plan.location.road_name,
            county=self.zone_plan.location.county,
        )
        self.rule_engine = WrongLaneRuleEngine(
            zone_plan=self.zone_plan,
            law_catalog=self.law_catalog,
        )
        self.risk_scorer = ExplainableRiskScorer()
        self.packager = EvidencePackager(
            output_root=config.evidence_dir,
            redaction_config=RedactionConfig(enabled=config.redact_media),
        )
        self.ledger = IncidentLedger(db_path=config.db_path)

    @staticmethod
    def _load_zones(path: Path) -> CameraZonePlan:
        from barabarawatch.rules.wrong_lane import load_zone_config

        return load_zone_config(path)

    def process_video(self, video_path: Path | str) -> PipelineSummary:
        """Process an MP4/video file and automatically capture 30-60s clips for violations."""
        src = Path(video_path)
        cap = cv2.VideoCapture(str(src))
        if not cap.isOpened():
            raise RuntimeError(f"Unable to open video source: {src}")

        fps = float(cap.get(cv2.CAP_PROP_FPS) or 25.0)
        if fps <= 0.5 or fps > 120.0:
            fps = 25.0

        buffer_max = max(
            float(self.config.buffer_max_seconds),
            float(self.config.pre_event_seconds) + 5.0,
        )
        ring = RollingClipBuffer(max_duration_seconds=buffer_max, fps=fps)

        frame_idx = 0
        peak_mb = 0.0
        captured_cases: list[str] = []
        pending_meta: dict[Path, _PendingRecordFinalize] = {}

        try:
            while True:
                if self.config.max_frames is not None and frame_idx >= self.config.max_frames:
                    break
                ok, frame = cap.read()
                if not ok:
                    break

                video_ts = frame_idx / fps
                telem = self.telemetry.get_at_offset(video_ts)

                # Run AI perception + tracking on raw frame
                tracks = self.detector.detect_and_track(frame)

                # Optionally draw configured lane polygons onto buffered evidence frames
                buf_frame = (
                    self.rule_engine.draw_zones(frame.copy())
                    if self.config.draw_zones_on_buffer
                    else frame
                )
                finished_clips = ring.push(
                    frame=buf_frame,
                    timestamp_sec=video_ts,
                    frame_index=frame_idx,
                    telemetry_summary=telem.format_hud_line(),
                )
                peak_mb = max(peak_mb, ring.memory_usage_mb)

                # Finalize manifests/hashes for any clips whose post-event window completed
                for done_path in finished_clips:
                    meta = pending_meta.pop(done_path, None)
                    if meta is not None:
                        self._finalize_case(meta, str(src))

                # Evaluate Kenya Traffic Act rules
                h, w = frame.shape[:2]
                violations = self.rule_engine.update(
                    tracks=tracks,
                    frame_width=w,
                    frame_height=h,
                    video_timestamp_sec=video_ts,
                    frame_index=frame_idx,
                    telemetry=telem,
                )

                for event in violations:
                    case_id = self.ledger.next_case_id(
                        county=telem.county,
                        year=telem.timestamp_eat.year,
                    )
                    tags = self.scene_tagger.tag_frame(frame)
                    nearby = self.ledger.count_nearby(telem.latitude, telem.longitude)
                    risk = self.risk_scorer.score_event(
                        offence_base_severity=event.offence.base_severity,
                        vehicle_class=event.vehicle_class,
                        timestamp_eat=telem.timestamp_eat,
                        metrics=event.metrics,
                        nearby_incident_count=nearby,
                        scene_tags=tags,
                    )

                    pkg = self.packager.prepare_case_paths(case_id)
                    self.packager.save_keyframe(frame, pkg, event, risk)

                    pre_s = max(self.config.pre_event_seconds, event.offence.evidence_pre_seconds)
                    post_s = self.config.post_event_seconds
                    annotator = self.packager.build_frame_annotator(case_id, event, risk)
                    job = ring.schedule_export(
                        case_id=case_id,
                        trigger_timestamp_sec=video_ts,
                        output_path=pkg.clip_path,
                        pre_seconds=float(pre_s),
                        post_seconds=float(post_s),
                        frame_annotator=annotator,
                    )

                    rec = IncidentRecord(
                        case_id=case_id,
                        created_at_eat=eat_now().isoformat(),
                        event_time_eat=telem.timestamp_eat.isoformat(),
                        offence_code=event.offence.code,
                        offence_name=event.offence.name,
                        statute_sections=event.offence.sections,
                        vehicle_class=event.vehicle_class,
                        road_name=telem.road_name,
                        county=telem.county,
                        latitude=telem.latitude,
                        longitude=telem.longitude,
                        risk_score=risk.score,
                        risk_level=risk.level,
                        risk_explanation=risk.to_dict(),
                        scene_tags=tags,
                        description=event.description,
                        status="PENDING_REVIEW",
                        clip_path=str(pkg.clip_path),
                        redacted_clip_path=None,
                        keyframe_path=str(pkg.keyframe_path),
                        manifest_path=str(pkg.manifest_path),
                        clip_sha256="",
                    )
                    self.ledger.insert(rec)
                    captured_cases.append(case_id)

                    meta = _PendingRecordFinalize(
                        pkg=pkg,
                        event=event,
                        risk=risk,
                        scene_tags=tags,
                        pre_seconds=pre_s,
                        post_seconds=post_s,
                    )
                    if job.completed:
                        self._finalize_case(meta, str(src))
                    else:
                        pending_meta[pkg.clip_path] = meta

                frame_idx += 1

            # Flush any pending clips still collecting post-event frames at EOF
            for done_path in ring.flush_pending_exports():
                meta = pending_meta.pop(done_path, None)
                if meta is not None:
                    self._finalize_case(meta, str(src))
        finally:
            cap.release()

        return PipelineSummary(
            source_video=str(src),
            frames_processed=frame_idx,
            fps=fps,
            incidents_captured=len(captured_cases),
            case_ids=captured_cases,
            peak_buffer_mb=round(peak_mb, 2),
        )

    def _finalize_case(self, meta: _PendingRecordFinalize, source_video: str) -> None:
        self.packager.finalize_manifest(
            pkg=meta.pkg,
            event=meta.event,
            risk=meta.risk,
            scene_tags=meta.scene_tags,
            source_video=source_video,
            pre_seconds=meta.pre_seconds,
            post_seconds=meta.post_seconds,
            generate_redacted_copy=False,
        )
        self.ledger.update_artifact_hashes(
            case_id=meta.pkg.case_id,
            clip_sha256=meta.pkg.clip_sha256,
            redacted_clip_path=str(meta.pkg.redacted_clip_path)
            if meta.pkg.redacted_clip_path
            else None,
        )
