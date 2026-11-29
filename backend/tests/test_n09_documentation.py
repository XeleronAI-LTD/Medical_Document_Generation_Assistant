"""N-09 : cinq contrôles HIPAA reliés à des exigences ; aucune mention de conformité."""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CONTROLS = ("Accès", "Audit", "Intégrité", "Authentification", "Transmission")
CLAIM = re.compile(r"conforme|conformité|compliant|compliance", re.IGNORECASE)
# Le SRS cite l'exigence elle-même ; hipaa-controles.md explique l'absence de déclaration.
SCANNED = [
    ROOT / "README.md",
    *ROOT.glob("docs/adr/*.md"),
    *ROOT.glob("docs/mesures/*.md"),
    *(ROOT / "frontend" / "src").glob("*.ts*"),
    *(ROOT / "backend" / "app").rglob("*.py"),
    *(ROOT / "backend" / "app").rglob("*.j2"),
    *(ROOT / "backend" / "app").rglob("*.yaml"),
]


def _controls_text() -> str:
    return (ROOT / "docs" / "hipaa-controles.md").read_text(encoding="utf-8")


def test_N09_each_hipaa_control_is_linked_to_requirements() -> None:
    rows = {
        line.split("|")[1].strip(): line
        for line in _controls_text().splitlines()
        if line.startswith("| ")
    }
    for control in CONTROLS:
        assert re.search(r"\b[FN]-\d{2}\b", rows[control]), control


def test_N09_known_gaps_are_documented() -> None:
    text = _controls_text()
    for limit in ("L-04", "L-08"):
        assert limit in text


def test_N09_no_conformity_claim_in_product_or_documentation() -> None:
    offenders = [
        str(path.relative_to(ROOT))
        for path in SCANNED
        if CLAIM.search(path.read_text(encoding="utf-8"))
    ]
    assert offenders == []
