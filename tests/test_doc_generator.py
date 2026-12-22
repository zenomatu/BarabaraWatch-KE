"""Tests ensuring automated documentation & model citations stay complete and synchronized."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import generate_docs  # noqa: E402


def test_generated_docs_contain_all_model_attributions() -> None:
    # Ensure check mode passes (docs in repo match registry.yaml & kenya_laws.yaml)
    changed = generate_docs.generate_all(ROOT, check_only=True)
    assert changed == [], f"Out-of-date docs: {changed}"

    citations_md = (ROOT / "CITATIONS.md").read_text(encoding="utf-8")
    citation_cff = (ROOT / "CITATION.cff").read_text(encoding="utf-8")
    notices_md = (ROOT / "THIRD_PARTY_NOTICES.md").read_text(encoding="utf-8")
    readme_md = (ROOT / "README.md").read_text(encoding="utf-8")

    # Every user-selected and starter GitHub creator must be explicitly credited
    expected_handles = [
        "lutzroeder",
        "xinyu1205",
        "interpretml",
        "seeARMS",
        "ultralytics",
        "ifzhang",
    ]
    for handle in expected_handles:
        assert handle in citations_md, f"Missing {handle} in CITATIONS.md"
        assert handle in readme_md, f"Missing {handle} in README.md"

    assert "Lutz Roeder" in citation_cff
    assert "Colin Armstrong" in citation_cff
    assert "AGPL-3.0" in notices_md
    assert "Apache-2.0" in notices_md
    assert "MIT" in notices_md
