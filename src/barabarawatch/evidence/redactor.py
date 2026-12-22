"""Kenya Data Protection Act (2019) privacy-by-design redaction engine.

During Phase 1 local concept testing, redaction is OFF by default per project
configuration (clips carry a clear 'DEV: UNREDACTED' HUD banner). When preparing
footage for public dashboards or Kenyan media sharing, enable `enabled=True` to
automatically Gaussian-blur faces and optional vehicle plate regions.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np


@dataclass
class RedactionConfig:
    """Controls what regions are blurred when generating a public/media packet."""

    enabled: bool = False  # Off by default in Phase 1 local testing; turn ON before media sharing
    blur_faces: bool = True
    blur_plate_regions: bool = True
    blur_kernel: int = 35


class PrivacyRedactor:
    """Applies Gaussian blur over detected faces and specified bounding boxes."""

    def __init__(self, config: RedactionConfig | None = None) -> None:
        self.config = config or RedactionConfig()
        cascade_path = Path(cv2.data.haarcascades) / "haarcascade_frontalface_default.xml"
        self._face_cascade = (
            cv2.CascadeClassifier(str(cascade_path)) if cascade_path.exists() else None
        )

    @staticmethod
    def _blur_box(
        img: np.ndarray,
        x1: int,
        y1: int,
        x2: int,
        y2: int,
        kernel: int = 35,
    ) -> None:
        h, w = img.shape[:2]
        rx1 = max(0, min(w - 1, int(x1)))
        ry1 = max(0, min(h - 1, int(y1)))
        rx2 = max(rx1 + 1, min(w, int(x2)))
        ry2 = max(ry1 + 1, min(h, int(y2)))
        roi = img[ry1:ry2, rx1:rx2]
        if roi.size == 0:
            return
        k = max(3, int(kernel) | 1)  # Must be odd
        img[ry1:ry2, rx1:rx2] = cv2.GaussianBlur(roi, (k, k), 0)

    def redact_frame(
        self,
        frame: np.ndarray,
        extra_boxes_xyxy: list[tuple[float, float, float, float]] | None = None,
        force: bool = False,
    ) -> np.ndarray:
        """Return a redacted copy of `frame` if redaction is enabled (or `force=True`)."""
        out = frame.copy()
        if not (self.config.enabled or force):
            return out

        if self.config.blur_faces and self._face_cascade is not None:
            gray = cv2.cvtColor(out, cv2.COLOR_BGR2GRAY)
            faces = self._face_cascade.detectMultiScale(
                gray, scaleFactor=1.15, minNeighbors=5, minSize=(20, 20)
            )
            for x, y, fw, fh in faces:
                self._blur_box(out, x, y, x + fw, y + fh, self.config.blur_kernel)

        if self.config.blur_plate_regions and extra_boxes_xyxy:
            for x1, y1, x2, y2 in extra_boxes_xyxy:
                self._blur_box(out, int(x1), int(y1), int(x2), int(y2), self.config.blur_kernel)

        return out

    def redact_video_file(
        self,
        input_mp4: Path | str,
        output_mp4: Path | str,
        extra_boxes_xyxy: list[tuple[float, float, float, float]] | None = None,
    ) -> Path:
        """Create a DPA-2019 redacted copy of an exported MP4 clip."""
        in_path = Path(input_mp4)
        out_path = Path(output_mp4)
        out_path.parent.mkdir(parents=True, exist_ok=True)

        cap = cv2.VideoCapture(str(in_path))
        if not cap.isOpened():
            raise RuntimeError(f"Could not open video for redaction: {in_path}")

        fps = cap.get(cv2.CAP_PROP_FPS) or 25.0
        width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        writer = cv2.VideoWriter(
            str(out_path),
            cv2.VideoWriter_fourcc(*"mp4v"),
            fps,
            (width, height),
        )
        try:
            while True:
                ok, frame = cap.read()
                if not ok:
                    break
                redacted = self.redact_frame(frame, extra_boxes_xyxy=extra_boxes_xyxy, force=True)
                cv2.putText(
                    redacted,
                    "DPA 2019 REDACTED PREVIEW",
                    (12, height - 14),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.55,
                    (0, 255, 180),
                    2,
                    cv2.LINE_AA,
                )
                writer.write(redacted)
        finally:
            cap.release()
            writer.release()

        return out_path
