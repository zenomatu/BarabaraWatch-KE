"""Forensic evidence packaging: HUD overlays, SHA-256 chain-of-custody, and manifests."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import cv2
import numpy as np

from barabarawatch.capture.ring_buffer import BufferedFrame
from barabarawatch.evidence.redactor import PrivacyRedactor, RedactionConfig
from barabarawatch.rules.wrong_lane import ViolationEvent
from barabarawatch.scoring.explainer import RiskExplanation


def compute_file_sha256(file_path: Path | str) -> str:
    """Compute hex SHA-256 hash of a file for tamper-evident evidence integrity."""
    h = hashlib.sha256()
    with Path(file_path).open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def stamp_hud_overlay(
    frame: np.ndarray,
    case_id: str,
    offence_code: str,
    statute_section: str,
    telemetry_line: str,
    risk_summary: str,
    is_redacted: bool = False,
) -> np.ndarray:
    """Stamp clean, non-overlapping 3-line forensic HUD strip onto a video frame."""
    out = frame.copy()
    h, w = out.shape[:2]
    scale = max(0.36, min(0.55, w / 1450.0))
    line_step = max(18, int(round(36 * scale)))
    bar_h = min(h // 3, line_step * 3 + 12)

    # Semi-transparent dark header strip
    overlay = out.copy()
    cv2.rectangle(overlay, (0, 0), (w, bar_h), (18, 22, 28), -1)
    out = cv2.addWeighted(overlay, 0.82, out, 0.18, 0)

    mode_badge = "DPA 2019 REDACTED" if is_redacted else "DEV: UNREDACTED (DO NOT PUBLISH)"
    badge_color = (80, 230, 140) if is_redacted else (0, 185, 255)

    max_chars = max(55, int(w / (11.5 * scale)))
    line1 = f"BarabaraWatch-KE | {case_id} | {offence_code} | {statute_section}"
    line2 = telemetry_line
    line3 = f"{mode_badge}  |  {risk_summary}"

    cv2.putText(
        out,
        line1[:max_chars],
        (10, line_step),
        cv2.FONT_HERSHEY_SIMPLEX,
        scale,
        (255, 255, 255),
        1,
        cv2.LINE_AA,
    )
    cv2.putText(
        out,
        line2[:max_chars],
        (10, line_step * 2),
        cv2.FONT_HERSHEY_SIMPLEX,
        scale * 0.92,
        (210, 225, 240),
        1,
        cv2.LINE_AA,
    )
    cv2.putText(
        out,
        line3[:max_chars],
        (10, line_step * 3),
        cv2.FONT_HERSHEY_SIMPLEX,
        scale * 0.90,
        badge_color,
        1,
        cv2.LINE_AA,
    )
    return out


@dataclass
class PackagedEvidence:
    """Paths and integrity metadata generated for one captured violation."""

    case_id: str
    evidence_dir: Path
    clip_path: Path
    keyframe_path: Path
    manifest_path: Path
    redacted_clip_path: Path | None = None
    clip_sha256: str = ""


class EvidencePackager:
    """Creates structured incident evidence folders containing clip, keyframe, and manifest."""

    def __init__(
        self,
        output_root: Path | str = "data/evidence",
        redaction_config: RedactionConfig | None = None,
    ) -> None:
        self.output_root = Path(output_root)
        self.output_root.mkdir(parents=True, exist_ok=True)
        self.redactor = PrivacyRedactor(redaction_config or RedactionConfig(enabled=False))

    def build_frame_annotator(
        self,
        case_id: str,
        event: ViolationEvent,
        risk: RiskExplanation,
    ):
        """Return a callback stamping HUD metadata onto each exported ring-buffer frame."""
        is_redacted = self.redactor.config.enabled

        def _annotate(img: np.ndarray, bf: BufferedFrame) -> np.ndarray:
            frame = (
                self.redactor.redact_frame(img, force=True) if is_redacted else img
            )
            telem_text = bf.telemetry_summary or event.telemetry.format_hud_line()
            return stamp_hud_overlay(
                frame=frame,
                case_id=case_id,
                offence_code=event.offence.code,
                statute_section=event.offence.sections.split(",")[0],
                telemetry_line=telem_text,
                risk_summary=f"Risk {risk.score:.0f}/100 ({risk.level})",
                is_redacted=is_redacted,
            )

        return _annotate

    def prepare_case_paths(self, case_id: str) -> PackagedEvidence:
        case_dir = self.output_root / case_id
        case_dir.mkdir(parents=True, exist_ok=True)
        return PackagedEvidence(
            case_id=case_id,
            evidence_dir=case_dir,
            clip_path=case_dir / f"{case_id}_clip.mp4",
            keyframe_path=case_dir / f"{case_id}_keyframe.jpg",
            manifest_path=case_dir / f"{case_id}_manifest.json",
        )

    def save_keyframe(
        self,
        keyframe: np.ndarray,
        pkg: PackagedEvidence,
        event: ViolationEvent,
        risk: RiskExplanation,
    ) -> Path:
        img = keyframe.copy()
        x1, y1, x2, y2 = map(int, event.bbox_xyxy)
        cv2.rectangle(img, (x1, y1), (x2, y2), (0, 0, 255), 3)
        cv2.putText(
            img,
            f"#{event.track_id} {event.vehicle_class} [{event.offence.code}]",
            (max(4, x1), max(22, y1 - 8)),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.55,
            (0, 0, 255),
            2,
            cv2.LINE_AA,
        )
        if self.redactor.config.enabled:
            img = self.redactor.redact_frame(img, force=True)
        img = stamp_hud_overlay(
            frame=img,
            case_id=pkg.case_id,
            offence_code=event.offence.code,
            statute_section=event.offence.sections.split(",")[0],
            telemetry_line=event.telemetry.format_hud_line(),
            risk_summary=f"Risk {risk.score:.0f}/100 ({risk.level})",
            is_redacted=self.redactor.config.enabled,
        )
        cv2.imwrite(str(pkg.keyframe_path), img)
        return pkg.keyframe_path

    def finalize_manifest(
        self,
        pkg: PackagedEvidence,
        event: ViolationEvent,
        risk: RiskExplanation,
        scene_tags: list[str],
        source_video: str,
        pre_seconds: int,
        post_seconds: int,
        generate_redacted_copy: bool = False,
    ) -> PackagedEvidence:
        """Compute SHA-256 hash once MP4 export finishes and write manifest JSON."""
        if pkg.clip_path.exists():
            pkg.clip_sha256 = compute_file_sha256(pkg.clip_path)
            if generate_redacted_copy:
                redacted_path = pkg.evidence_dir / f"{pkg.case_id}_redacted.mp4"
                self.redactor.redact_video_file(pkg.clip_path, redacted_path)
                pkg.redacted_clip_path = redacted_path

        manifest: dict[str, Any] = {
            "case_id": pkg.case_id,
            "source_video": source_video,
            "redacted_default_clip": self.redactor.config.enabled,
            "clip_window_seconds": {
                "pre_event": pre_seconds,
                "post_event": post_seconds,
            },
            "offence": {
                "code": event.offence.code,
                "name": event.offence.name,
                "statute": event.offence.statute,
                "sections": event.offence.sections,
                "typical_penalty": event.offence.typical_penalty,
            },
            "detection": {
                "track_id": event.track_id,
                "vehicle_class": event.vehicle_class,
                "confidence": round(event.confidence, 4),
                "bbox_xyxy": [round(v, 1) for v in event.bbox_xyxy],
                "zone_id": event.zone_id,
                "zone_name": event.zone_name,
                "video_timestamp_sec": round(event.video_timestamp_sec, 3),
                "frame_index": event.frame_index,
                "metrics": event.metrics,
                "description": event.description,
                "scene_tags": scene_tags,
            },
            "telemetry": event.telemetry.to_dict(),
            "risk_explanation": risk.to_dict(),
            "artifacts": {
                "clip_path": str(pkg.clip_path),
                "clip_sha256": pkg.clip_sha256,
                "redacted_clip_path": str(pkg.redacted_clip_path)
                if pkg.redacted_clip_path
                else None,
                "keyframe_path": str(pkg.keyframe_path),
            },
        }
        pkg.manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
        return pkg
