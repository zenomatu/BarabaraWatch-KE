"""Optional Recognize Anything (RAM++) open-set scene tagger adapter.

Integrates `xinyu1205/recognize-anything` (Apache-2.0) to enrich violation keyframes
with open-vocabulary Kenyan road context tags (e.g., bus, motorcycle, pedestrian,
traffic light, pavement, smoke, night). Falls back cleanly to a lightweight
brightness/color heuristic tagger when RAM++ weights are not yet installed.
"""

from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np

from barabarawatch.models.base import BaseSceneTagger


class RAMPlusSceneTagger(BaseSceneTagger):
    """Open-set image tagger powered by RAM++ when installed, with graceful fallback."""

    registry_model_ids = ("recognize-anything",)

    def __init__(
        self,
        checkpoint_path: Path | str | None = None,
        image_size: int = 384,
        device: str = "cuda",
    ) -> None:
        self.checkpoint_path = Path(checkpoint_path) if checkpoint_path else None
        self.image_size = image_size
        self.device = device
        self._ram_model = None
        self._transform = None
        self._inference_fn = None
        self.backend_name = "heuristic_fallback"

        if self.checkpoint_path is not None and self.checkpoint_path.exists():
            self._try_load_ram()

    def _try_load_ram(self) -> None:
        try:
            import torch
            from ram import get_transform, inference_ram
            from ram.models import ram_plus

            resolved_device = (
                self.device
                if (self.device == "cpu" or torch.cuda.is_available())
                else "cpu"
            )
            self._transform = get_transform(image_size=self.image_size)
            model = ram_plus(
                pretrained=str(self.checkpoint_path),
                image_size=self.image_size,
                vit="swin_l",
            )
            model.eval()
            self._ram_model = model.to(resolved_device)
            self._inference_fn = inference_ram
            self.device = resolved_device
            self.backend_name = "recognize_anything_ram_plus"
        except Exception:
            # Keep graceful fallback if optional `ram` package isn't installed yet
            self._ram_model = None
            self.backend_name = "heuristic_fallback"

    def tag_frame(self, frame: np.ndarray) -> list[str]:
        if self._ram_model is not None and self._transform is not None and self._inference_fn is not None:
            from PIL import Image

            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            pil_img = Image.fromarray(rgb)
            tensor = self._transform(pil_img).unsqueeze(0).to(self.device)
            res = self._inference_fn(tensor, self._ram_model)
            # inference_ram returns (english_tags_str, chinese_tags_str)
            english_tags = res[0] if isinstance(res, tuple) else str(res)
            return [t.strip().lower() for t in english_tags.split("|") if t.strip()]

        # Lightweight zero-dependency visual context fallback
        tags: list[str] = ["road", "traffic"]
        hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
        mean_v = float(np.mean(hsv[:, :, 2]))
        if mean_v < 65:
            tags.append("night_or_low_light")
        elif mean_v > 175:
            tags.append("bright_daylight")
        else:
            tags.append("daytime")
        return tags
