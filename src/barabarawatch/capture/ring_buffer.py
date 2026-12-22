"""Memory-safe rolling 30-60 second video ring buffer.

Storing 60 seconds of raw 1080p BGR frames in RAM consumes ~11 GB.
This module JPEG-compresses each buffered frame in memory (typically ~35-60 KB/frame),
keeping a full 60-second pre-event buffer under ~90 MB while allowing instant
timestamp-accurate export of [t - pre_seconds, t + post_seconds] incident clips.
"""

from __future__ import annotations

from collections import deque
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

import cv2
import numpy as np


@dataclass(slots=True)
class BufferedFrame:
    """Single JPEG-compressed frame stored inside the rolling ring buffer."""

    timestamp_sec: float
    frame_index: int
    jpeg_bytes: bytes
    width: int
    height: int
    telemetry_summary: str = ""

    def decode(self) -> np.ndarray:
        """Decode compressed JPEG bytes back into a BGR OpenCV image."""
        arr = np.frombuffer(self.jpeg_bytes, dtype=np.uint8)
        img = cv2.imdecode(arr, cv2.IMREAD_COLOR)
        if img is None:
            raise ValueError(f"Failed to decode buffered frame #{self.frame_index}")
        return img


@dataclass
class PendingClipExport:
    """Tracks an incident clip waiting for post-event frames before writing to disk."""

    case_id: str
    trigger_timestamp_sec: float
    end_timestamp_sec: float
    output_path: Path
    frames: list[BufferedFrame] = field(default_factory=list)
    frame_annotator: Callable[[np.ndarray, BufferedFrame], np.ndarray] | None = None
    completed: bool = False


class RollingClipBuffer:
    """Time-bounded compressed rolling buffer supporting 30s-60s pre-event recording."""

    def __init__(
        self,
        max_duration_seconds: float = 60.0,
        fps: float = 25.0,
        jpeg_quality: int = 82,
        max_width: int | None = 1280,
    ) -> None:
        if max_duration_seconds <= 0:
            raise ValueError("max_duration_seconds must be positive")
        if fps <= 0:
            raise ValueError("fps must be positive")
        if not (10 <= jpeg_quality <= 100):
            raise ValueError("jpeg_quality must be between 10 and 100")

        self.max_duration_seconds = float(max_duration_seconds)
        self.fps = float(fps)
        self.jpeg_quality = int(jpeg_quality)
        self.max_width = max_width
        self._frames: deque[BufferedFrame] = deque()
        self._total_bytes: int = 0
        self._pending_exports: list[PendingClipExport] = []

    @property
    def frame_count(self) -> int:
        return len(self._frames)

    @property
    def duration_seconds(self) -> float:
        if len(self._frames) < 2:
            return 0.0
        return self._frames[-1].timestamp_sec - self._frames[0].timestamp_sec

    @property
    def memory_usage_mb(self) -> float:
        return self._total_bytes / (1024 * 1024)

    def _encode_frame(
        self,
        frame: np.ndarray,
        timestamp_sec: float,
        frame_index: int,
        telemetry_summary: str = "",
    ) -> BufferedFrame:
        img = frame
        h, w = img.shape[:2]
        if self.max_width is not None and w > self.max_width:
            scale = self.max_width / float(w)
            new_w = self.max_width
            new_h = max(2, int(round(h * scale)))
            # Keep even dimensions for MP4 codec compatibility
            new_h = new_h - (new_h % 2)
            img = cv2.resize(img, (new_w, new_h), interpolation=cv2.INTER_AREA)
            h, w = img.shape[:2]

        ok, encoded = cv2.imencode(
            ".jpg",
            img,
            [int(cv2.IMWRITE_JPEG_QUALITY), self.jpeg_quality],
        )
        if not ok:
            raise RuntimeError(f"OpenCV failed to JPEG-encode frame #{frame_index}")

        raw_bytes = encoded.tobytes()
        return BufferedFrame(
            timestamp_sec=float(timestamp_sec),
            frame_index=int(frame_index),
            jpeg_bytes=raw_bytes,
            width=w,
            height=h,
            telemetry_summary=telemetry_summary,
        )

    def push(
        self,
        frame: np.ndarray,
        timestamp_sec: float,
        frame_index: int,
        telemetry_summary: str = "",
    ) -> list[Path]:
        """Add a frame to the rolling buffer and advance any pending post-event exports.

        Returns paths of any pending incident clips finalized on this frame.
        """
        bf = self._encode_frame(frame, timestamp_sec, frame_index, telemetry_summary)
        self._frames.append(bf)
        self._total_bytes += len(bf.jpeg_bytes)

        # Evict frames older than max_duration_seconds relative to newest frame
        cutoff = bf.timestamp_sec - self.max_duration_seconds
        while self._frames and self._frames[0].timestamp_sec < cutoff:
            old = self._frames.popleft()
            self._total_bytes -= len(old.jpeg_bytes)

        # Feed pending post-event exports
        finished_paths: list[Path] = []
        still_pending: list[PendingClipExport] = []
        for job in self._pending_exports:
            if bf.timestamp_sec <= job.end_timestamp_sec:
                job.frames.append(bf)
                still_pending.append(job)
            else:
                self._write_frames_to_mp4(job.frames, job.output_path, job.frame_annotator)
                job.completed = True
                finished_paths.append(job.output_path)
        self._pending_exports = still_pending
        return finished_paths

    def slice_window(
        self,
        end_timestamp_sec: float,
        pre_seconds: float = 30.0,
    ) -> list[BufferedFrame]:
        """Return buffered frames in [end_timestamp_sec - pre_seconds, end_timestamp_sec]."""
        start_ts = end_timestamp_sec - float(pre_seconds)
        return [
            f
            for f in self._frames
            if start_ts <= f.timestamp_sec <= end_timestamp_sec
        ]

    def schedule_export(
        self,
        case_id: str,
        trigger_timestamp_sec: float,
        output_path: Path | str,
        pre_seconds: float = 30.0,
        post_seconds: float = 5.0,
        frame_annotator: Callable[[np.ndarray, BufferedFrame], np.ndarray] | None = None,
    ) -> PendingClipExport:
        """Snapshot the preceding 30-60s immediately and collect post_seconds before writing."""
        out_path = Path(output_path)
        pre_frames = self.slice_window(trigger_timestamp_sec, pre_seconds=pre_seconds)
        job = PendingClipExport(
            case_id=case_id,
            trigger_timestamp_sec=float(trigger_timestamp_sec),
            end_timestamp_sec=float(trigger_timestamp_sec) + float(post_seconds),
            output_path=out_path,
            frames=list(pre_frames),
            frame_annotator=frame_annotator,
        )
        if post_seconds <= 0:
            self._write_frames_to_mp4(job.frames, job.output_path, job.frame_annotator)
            job.completed = True
        else:
            self._pending_exports.append(job)
        return job

    def flush_pending_exports(self) -> list[Path]:
        """Finalize any in-flight incident exports (e.g., when a video file reaches EOF)."""
        finished: list[Path] = []
        for job in self._pending_exports:
            if job.frames:
                self._write_frames_to_mp4(job.frames, job.output_path, job.frame_annotator)
                job.completed = True
                finished.append(job.output_path)
        self._pending_exports.clear()
        return finished

    def _write_frames_to_mp4(
        self,
        frames: list[BufferedFrame],
        output_path: Path,
        frame_annotator: Callable[[np.ndarray, BufferedFrame], np.ndarray] | None = None,
    ) -> Path:
        if not frames:
            raise ValueError("Cannot export clip: no buffered frames available")

        output_path.parent.mkdir(parents=True, exist_ok=True)
        width, height = frames[0].width, frames[0].height

        # Estimate effective FPS from timestamps if multiple frames exist
        fps = self.fps
        if len(frames) >= 2:
            span = frames[-1].timestamp_sec - frames[0].timestamp_sec
            if span > 0.1:
                fps = max(1.0, min(60.0, (len(frames) - 1) / span))

        fourcc = cv2.VideoWriter_fourcc(*"mp4v")
        writer = cv2.VideoWriter(str(output_path), fourcc, fps, (width, height))
        if not writer.isOpened():
            raise RuntimeError(f"Failed to open VideoWriter for {output_path}")

        try:
            for bf in frames:
                img = bf.decode()
                if img.shape[1] != width or img.shape[0] != height:
                    img = cv2.resize(img, (width, height))
                if frame_annotator is not None:
                    img = frame_annotator(img, bf)
                writer.write(img)
        finally:
            writer.release()

        return output_path
