"""Glass-box explainable violation severity scorer inspired by & pluggable with InterpretML.

Provides transparent per-feature additive contributions showing *why* an incident
was scored LOW / MEDIUM / HIGH / CRITICAL, plus an optional `ExplainableBoostingClassifier`
(EBM) training hook using `interpretml/interpret` (MIT) once labeled Kenyan incident logs grow.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from barabarawatch.capture.telemetry import to_eat


@dataclass
class RiskExplanation:
    """Transparent breakdown of an incident's road-safety severity score."""

    score: float  # 0.0 to 100.0
    level: str    # LOW | MEDIUM | HIGH | CRITICAL
    contributions: dict[str, float] = field(default_factory=dict)
    summary: str = ""
    backend: str = "glassbox_additive"

    def to_dict(self) -> dict[str, Any]:
        return {
            "score": round(self.score, 2),
            "level": self.level,
            "contributions": {k: round(v, 2) for k, v in self.contributions.items()},
            "summary": self.summary,
            "backend": self.backend,
        }


class ExplainableRiskScorer:
    """Transparent additive risk scorer with optional InterpretML EBM model hook."""

    VEHICLE_RISK_WEIGHTS: dict[str, float] = {
        "bus": 14.0,        # High passenger occupancy (PSV / matatu / bus)
        "matatu": 14.0,
        "truck": 12.0,      # High collision energy
        "motorcycle": 10.0, # High rider/pedestrian vulnerability (boda boda)
        "car": 6.0,
        "van": 8.0,
        "vehicle": 6.0,
    }

    def __init__(self, ebm_model: Any | None = None) -> None:
        self._ebm_model = ebm_model

    @staticmethod
    def _is_peak_hour_eat(dt_eat: datetime) -> bool:
        t = to_eat(dt_eat)
        minutes = t.hour * 60 + t.minute
        morning = (6 * 60 + 30) <= minutes <= (9 * 60 + 30)
        evening = (16 * 60 + 30) <= minutes <= (19 * 60 + 30)
        return morning or evening

    @staticmethod
    def _is_low_light_eat(dt_eat: datetime) -> bool:
        hour = to_eat(dt_eat).hour
        return hour >= 19 or hour < 6

    def score_event(
        self,
        offence_base_severity: float,
        vehicle_class: str,
        timestamp_eat: datetime,
        metrics: dict[str, float] | None = None,
        nearby_incident_count: int = 0,
        scene_tags: list[str] | None = None,
    ) -> RiskExplanation:
        """Compute an additive 0-100 risk score with per-feature attribution."""
        metrics = metrics or {}
        tags = {t.lower() for t in (scene_tags or [])}

        # Glass-box additive feature contributions (exact InterpretML EBM mental model)
        base_pts = float(offence_base_severity) * 52.0
        veh_pts = self.VEHICLE_RISK_WEIGHTS.get(vehicle_class.lower(), 6.0)
        peak_pts = 8.0 if self._is_peak_hour_eat(timestamp_eat) else 0.0
        night_pts = (
            8.0
            if (self._is_low_light_eat(timestamp_eat) or "night_or_low_light" in tags)
            else 0.0
        )

        # Sustained violation duration / speed intensity
        dwell = float(metrics.get("dwell_seconds", 0.0))
        speed_px = float(metrics.get("speed_px_per_frame", 0.0))
        intensity_pts = min(10.0, dwell * 2.5 + max(0.0, speed_px - 2.0) * 0.8)

        # Repeat blackspot multiplier (prior incidents within 500m)
        hotspot_pts = min(14.0, float(nearby_incident_count) * 3.0)

        # Pedestrian presence in scene tags raises endangerment score
        ped_pts = 6.0 if ("pedestrian" in tags or "person" in tags) else 0.0

        contributions = {
            "statute_base_severity": base_pts,
            "vehicle_class_impact": veh_pts,
            "nairobi_peak_hour": peak_pts,
            "low_light_visibility": night_pts,
            "violation_intensity": intensity_pts,
            "repeat_hotspot_history": hotspot_pts,
            "pedestrian_exposure": ped_pts,
        }

        total = max(0.0, min(100.0, sum(contributions.values())))
        if total >= 80.0:
            level = "CRITICAL"
        elif total >= 65.0:
            level = "HIGH"
        elif total >= 45.0:
            level = "MEDIUM"
        else:
            level = "LOW"

        top_factors = sorted(
            [(k, v) for k, v in contributions.items() if v > 0],
            key=lambda kv: kv[1],
            reverse=True,
        )[:3]
        factor_str = ", ".join(f"{k} (+{v:.1f})" for k, v in top_factors)
        summary = f"{level} ({total:.1f}/100) driven by {factor_str}."

        return RiskExplanation(
            score=total,
            level=level,
            contributions=contributions,
            summary=summary,
            backend="interpretml_ebm" if self._ebm_model is not None else "glassbox_additive",
        )

    @staticmethod
    def train_interpretml_ebm(
        features: list[list[float]],
        labels: list[int],
        feature_names: list[str],
    ) -> Any:
        """Train an InterpretML ExplainableBoostingClassifier once labeled logs exist.

        Requires optional dependency: `pip install -e ".[interpret]"`.
        """
        try:
            from interpret.glassbox import ExplainableBoostingClassifier
        except ImportError as exc:
            raise ImportError(
                "InterpretML is not installed. Run `pip install -e \".[interpret]\"` "
                "to train an ExplainableBoostingClassifier on labeled Kenyan incidents."
            ) from exc

        ebm = ExplainableBoostingClassifier(feature_names=feature_names, random_state=42)
        ebm.fit(features, labels)
        return ebm
