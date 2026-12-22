"""Modular AI model interfaces, registry loader, detectors, and RAM++ scene tagger."""

from .base import BaseDetectorTracker, BaseSceneTagger, ModelEntry, ModelRegistry
from .detectors import MotionContourTracker, UltralyticsYoloTracker, create_detector
from .ram_tagger import RAMPlusSceneTagger

__all__ = [
    "BaseDetectorTracker",
    "BaseSceneTagger",
    "ModelEntry",
    "ModelRegistry",
    "MotionContourTracker",
    "UltralyticsYoloTracker",
    "create_detector",
    "RAMPlusSceneTagger",
]
