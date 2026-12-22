"""Pluggable vehicle detector + multi-object tracker implementations.

Includes:
1. UltralyticsYoloTracker: Real-time YOLO11/YOLOv8 + ByteTrack (GPU-accelerated, ONNX exportable for Netron).
2. MotionContourTracker: Zero-download OpenCV MOG2 + IoU tracker for offline testing & CI verification.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np

from barabarawatch.models.base import BaseDetectorTracker
from barabarawatch.rules.wrong_lane import TrackedVehicle

COCO_ROAD_CLASSES: dict[int, str] = {
    0: "person",
    1: "bicycle",
    2: "car",
    3: "motorcycle",
    5: "bus",
    7: "truck",
}


class UltralyticsYoloTracker(BaseDetectorTracker):
    """Wraps Ultralytics YOLO + ByteTrack with automatic CUDA support and Netron ONNX export."""

    registry_model_ids = ("ultralytics-yolo", "bytetrack")

    def __init__(
        self,
        weights: str = "yolo11n.pt",
        conf: float = 0.30,
        device: str | None = None,
        tracker_cfg: str = "bytetrack.yaml",
    ) -> None:
        try:
            from ultralytics import YOLO
        except ImportError as exc:
            raise ImportError(
                "Ultralytics is not installed. Run `pip install -e \".[vision]\"` "
                "or switch to `--detector motion` for zero-dependency testing."
            ) from exc

        self.weights = weights
        self.conf = conf
        self.tracker_cfg = tracker_cfg
        self.device = device
        self._model = YOLO(weights)

    def detect_and_track(self, frame: np.ndarray) -> list[TrackedVehicle]:
        results = self._model.track(
            source=frame,
            persist=True,
            conf=self.conf,
            classes=list(COCO_ROAD_CLASSES.keys()),
            tracker=self.tracker_cfg,
            device=self.device,
            verbose=False,
        )
        tracks: list[TrackedVehicle] = []
        if not results:
            return tracks

        boxes = results[0].boxes
        if boxes is None or boxes.id is None:
            return tracks

        xyxys = boxes.xyxy.cpu().numpy()
        confs = boxes.conf.cpu().numpy()
        clss = boxes.cls.cpu().numpy().astype(int)
        ids = boxes.id.cpu().numpy().astype(int)

        for xyxy, conf, cls_id, track_id in zip(xyxys, confs, clss, ids):
            label = COCO_ROAD_CLASSES.get(int(cls_id))
            if label is None:
                continue
            tracks.append(
                TrackedVehicle(
                    track_id=int(track_id),
                    class_name=label,
                    confidence=float(conf),
                    bbox_xyxy=(
                        float(xyxy[0]),
                        float(xyxy[1]),
                        float(xyxy[2]),
                        float(xyxy[3]),
                    ),
                )
            )
        return tracks

    def export_onnx(self, output_dir: Path | str | None = None) -> Path:
        """Export model weights to ONNX so they can be inspected visually in Netron."""
        exported = Path(self._model.export(format="onnx", simplify=False))
        if output_dir is not None:
            dest_dir = Path(output_dir)
            dest_dir.mkdir(parents=True, exist_ok=True)
            dest = dest_dir / exported.name
            if exported.resolve() != dest.resolve():
                dest.write_bytes(exported.read_bytes())
                return dest
        return exported


@dataclass
class _ActiveTrack:
    track_id: int
    bbox: tuple[float, float, float, float]
    missed: int = 0


def _bbox_iou(
    a: tuple[float, float, float, float],
    b: tuple[float, float, float, float],
) -> float:
    x1 = max(a[0], b[0])
    y1 = max(a[1], b[1])
    x2 = min(a[2], b[2])
    y2 = min(a[3], b[3])
    inter = max(0.0, x2 - x1) * max(0.0, y2 - y1)
    if inter <= 0:
        return 0.0
    area_a = max(0.0, a[2] - a[0]) * max(0.0, a[3] - a[1])
    area_b = max(0.0, b[2] - b[0]) * max(0.0, b[3] - b[1])
    return inter / max(1e-6, area_a + area_b - inter)


class MotionContourTracker(BaseDetectorTracker):
    """Lightweight OpenCV MOG2 motion detector + greedy IoU tracker (zero model downloads).

    Useful for instant offline verification, unit tests, and fixed-camera prototyping
    before downloading deep neural network weights.
    """

    registry_model_ids = ("bytetrack",)

    def __init__(
        self,
        min_area: int = 900,
        iou_threshold: float = 0.15,
        max_missed: int = 10,
    ) -> None:
        self.min_area = min_area
        self.iou_threshold = iou_threshold
        self.max_missed = max_missed
        self._bg = cv2.createBackgroundSubtractorMOG2(
            history=120, varThreshold=32, detectShadows=False
        )
        self._tracks: list[_ActiveTrack] = []
        self._next_id = 1

    def detect_and_track(self, frame: np.ndarray) -> list[TrackedVehicle]:
        mask = self._bg.apply(frame)
        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
        mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel)
        mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel)

        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        detections: list[tuple[float, float, float, float]] = []
        for cnt in contours:
            if cv2.contourArea(cnt) < self.min_area:
                continue
            x, y, w, h = cv2.boundingRect(cnt)
            detections.append((float(x), float(y), float(x + w), float(y + h)))

        # Greedy IoU matching
        unmatched_dets = set(range(len(detections)))
        matched_tracks: list[TrackedVehicle] = []

        for trk in self._tracks:
            best_idx = -1
            best_score = self.iou_threshold
            for idx in unmatched_dets:
                score = _bbox_iou(trk.bbox, detections[idx])
                if score > best_score:
                    best_score = score
                    best_idx = idx
            if best_idx >= 0:
                trk.bbox = detections[best_idx]
                trk.missed = 0
                unmatched_dets.remove(best_idx)
                matched_tracks.append(
                    TrackedVehicle(
                        track_id=trk.track_id,
                        class_name="vehicle",
                        confidence=0.75,
                        bbox_xyxy=trk.bbox,
                    )
                )
            else:
                trk.missed += 1

        self._tracks = [t for t in self._tracks if t.missed <= self.max_missed]

        for idx in sorted(unmatched_dets):
            bbox = detections[idx]
            new_trk = _ActiveTrack(track_id=self._next_id, bbox=bbox)
            self._next_id += 1
            self._tracks.append(new_trk)
            matched_tracks.append(
                TrackedVehicle(
                    track_id=new_trk.track_id,
                    class_name="vehicle",
                    confidence=0.75,
                    bbox_xyxy=bbox,
                )
            )

        return matched_tracks


def create_detector(
    backend: str = "yolo",
    weights: str = "yolo11n.pt",
    conf: float = 0.30,
    device: str | None = None,
) -> BaseDetectorTracker:
    """Factory creating either Ultralytics YOLO+ByteTrack or fallback MotionContourTracker."""
    mode = backend.strip().lower()
    if mode == "yolo":
        return UltralyticsYoloTracker(weights=weights, conf=conf, device=device)
    if mode == "motion":
        return MotionContourTracker()
    raise ValueError(f"Unsupported detector backend '{backend}'. Choose 'yolo' or 'motion'.")
