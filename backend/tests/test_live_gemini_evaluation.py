"""Évaluation réelle sur Gemini (données synthétiques) : F-10, F-11, N-07, S-02 et durées mesurées.

Désactivée par défaut (appels réseau et quota). Exécution locale :
    RUN_LIVE_LLM_TESTS=1 GEMINI_API_KEY=... uv run pytest -s tests/test_live_gemini_evaluation.py
L'option -s affiche la durée de chaque génération (LIVE ...).
"""

import json
import os
import time
from pathlib import Path
from typing import Any

import pytest

from tests.conftest import Api
from tests.test_generation_jalon4 import _validated

pytestmark = pytest.mark.skipif(
    os.environ.get("RUN_LIVE_LLM_TESTS") != "1" or not os.environ.get("GEMINI_API_KEY"),
    reason="évaluation réelle désactivée (RUN_LIVE_LLM_TESTS=1 et GEMINI_API_KEY requis)",
)

CASES: list[dict[str, Any]] = json.loads(
    (Path(__file__).parent.parent / "eval" / "cases.json").read_text(encoding="utf-8")
)


INVENTED_SECTIONS = ("Medications", "Allergies and adverse reactions")
_INVENTED_BY_CASE: dict[str, int] = {}


def _invented_count(sections: dict[str, Any], text: str) -> int:
    """Allergies/médicaments PROVIDED avec une citation absente du texte source (mot pour mot)."""
    return sum(
        1
        for name in INVENTED_SECTIONS
        if sections[name]["status"] == "PROVIDED"
        and any(source["citation"] not in text for source in sections[name]["sources"])
    )


def _timing(log_dir: Path) -> dict[str, Any]:
    """Dernier événement generation_timed (N-02) : durées LLM, contrôle et total."""
    lines = [
        line
        for path in log_dir.glob("xeleron.log*")
        for line in path.read_text(encoding="utf-8").splitlines()
        if "generation_timed" in line
    ]
    return json.loads(lines[-1]) if lines else {}


@pytest.mark.parametrize("case", CASES, ids=[case["id"] for case in CASES])
def test_F11_live_gemini_generation_follows_the_evaluation_case(
    api: Api, case: dict[str, Any], log_dir: Path
) -> None:
    consultation_id = _validated(api)
    saved = api.client.put(
        f"/consultations/{consultation_id}/text", json={"text": case["text"]}, headers=api.headers()
    )
    assert saved.status_code == 200
    started = time.monotonic()
    response = api.client.post(
        f"/consultations/{consultation_id}/documents",
        json={"documentType": "clinical_note"},
        headers=api.headers(),
    )
    elapsed = time.monotonic() - started
    print(f"\nLIVE {case['id']} status={response.status_code} duration_s={elapsed:.2f}")
    print(f"LIVE_TIMING {case['id']} {_timing(log_dir)}")
    assert response.status_code == 201, response.text

    sections = {s["name"]: s for s in response.json()["sections"]["sections"]}
    for name in case["provided"]:
        assert sections[name]["status"] == "PROVIDED", name
        assert sections[name]["sources"], name
    for name in case["not_provided"]:
        assert sections[name]["status"] == "NOT_PROVIDED", name
        assert sections[name]["content"] is None, name
    shown = " ".join(str(s["content"] or "") for s in sections.values()).lower()
    for word in case["forbidden"]:
        assert word.lower() not in shown, word
    invented = _invented_count(sections, case["text"])
    _INVENTED_BY_CASE[case["id"]] = invented
    print(f"LIVE_COUNTER {case['id']} allergies_medications_invented={invented}")
    assert invented == 0, case["id"]


def test_N17_live_allergies_medications_invented_counter_is_zero() -> None:
    """Compteur du rapport : somme sur les cas exécutés (0 attendu)."""
    total = sum(_INVENTED_BY_CASE.values())
    print(f"\nLIVE_SUMMARY cases={len(_INVENTED_BY_CASE)} allergies_medications_invented={total}")
    assert total == 0
