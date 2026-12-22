"""Structured loader for Kenya Traffic Act (Cap. 403) offence metadata."""

from __future__ import annotations

from pathlib import Path

import yaml
from pydantic import BaseModel, Field


class OffenceDefinition(BaseModel):
    """Single Kenya road traffic offence mapped to Traffic Act Cap. 403."""

    code: str
    name: str
    kenya_context: str
    statute: str
    sections: str
    typical_penalty: str
    base_severity: float = Field(ge=0.0, le=1.0)
    evidence_pre_seconds: int = Field(default=30, ge=5, le=120)
    evidence_post_seconds: int = Field(default=5, ge=0, le=30)
    phase: str
    ai_method: str


class KenyaLawCatalog(BaseModel):
    """Full catalog loaded from `config/kenya_laws.yaml`."""

    jurisdiction: str
    primary_statute: str
    timezone: str = "Africa/Nairobi"
    offences: list[OffenceDefinition]

    def get(self, code: str) -> OffenceDefinition:
        for offence in self.offences:
            if offence.code == code:
                return offence
        raise KeyError(f"Unknown Kenya traffic offence code: {code}")

    def by_code(self) -> dict[str, OffenceDefinition]:
        return {o.code: o for o in self.offences}

    @classmethod
    def from_yaml(cls, path: Path | str) -> KenyaLawCatalog:
        data = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
        return cls.model_validate(data)
