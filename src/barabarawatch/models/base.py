"""Abstract interfaces for pluggable AI models and citation registry enforcement."""

from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path

import numpy as np
import yaml
from pydantic import BaseModel

from barabarawatch.rules.wrong_lane import TrackedVehicle


class ModelEntry(BaseModel):
    """Single model/tool attribution record in `models/registry.yaml`."""

    id: str
    name: str
    category: str
    role: str
    author: str
    github_user: str
    repo_url: str
    license: str
    doi: str = ""
    status: str
    how_used: str
    citation_text: str
    citation_bibtex: str


class ProjectMeta(BaseModel):
    name: str
    version: str
    author_given: str
    author_family: str
    github_user: str
    repo_url: str
    license: str
    description: str


class ModelRegistry(BaseModel):
    """Loads `models/registry.yaml` so every integrated model has enforced attribution."""

    project: ProjectMeta
    models: list[ModelEntry]

    def get(self, model_id: str) -> ModelEntry:
        for m in self.models:
            if m.id == model_id:
                return m
        raise KeyError(
            f"Model '{model_id}' is not registered in models/registry.yaml. "
            "Register its author, license, and citation before use."
        )

    @classmethod
    def from_yaml(cls, path: Path | str) -> ModelRegistry:
        raw = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
        return cls.model_validate(raw)


class BaseDetectorTracker(ABC):
    """Interface for any vehicle/road-user detector + multi-object tracker backend."""

    registry_model_ids: tuple[str, ...] = ()

    @abstractmethod
    def detect_and_track(self, frame: np.ndarray) -> list[TrackedVehicle]:
        """Run detection + tracking on a BGR frame and return active vehicle tracks."""


class BaseSceneTagger(ABC):
    """Interface for open-set scene tagging models (e.g., RAM++ recognize-anything)."""

    registry_model_ids: tuple[str, ...] = ()

    @abstractmethod
    def tag_frame(self, frame: np.ndarray) -> list[str]:
        """Return descriptive scene tags for a BGR keyframe."""
