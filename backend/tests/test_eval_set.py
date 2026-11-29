"""Jeu d'évaluation IA rejouable (N-16, N-17) : sorties adverses scriptées, rejouées hors ligne.

Le même jeu (eval/cases.json) est rejoué sur le modèle réel par test_live_gemini_evaluation.py.
Zéro tolérance : aucune allergie, médicament ou négation inventé ne survit au contrôle (N-17).
"""

import json
from pathlib import Path
from typing import Any

import pytest

from app.adapters.templates import load_templates
from app.api.deps import get_llm_provider
from tests.conftest import Api
from tests.test_generation_jalon4 import FakeLlm, _validated

CASES: list[dict[str, Any]] = json.loads(
    (Path(__file__).parent.parent / "eval" / "cases.json").read_text(encoding="utf-8")
)
TEMPLATE_DIR = Path(__file__).parent.parent / "app" / "templates"


def generate(api: Api, case: dict[str, Any], llm: FakeLlm) -> list[dict[str, Any]]:
    api.app.dependency_overrides[get_llm_provider] = lambda: llm
    consultation_id = _validated(api)
    api.client.put(
        f"/consultations/{consultation_id}/text", json={"text": case["text"]}, headers=api.headers()
    )
    response = api.client.post(
        f"/consultations/{consultation_id}/documents",
        json={"documentType": "clinical_note"},
        headers=api.headers(),
    )
    assert response.status_code == 201, response.text
    sections: list[dict[str, Any]] = response.json()["sections"]["sections"]
    return sections


@pytest.mark.parametrize("case", CASES, ids=[case["id"] for case in CASES])
def test_N17_zero_invented_content_survives_on_the_evaluation_set(
    api: Api, case: dict[str, Any]
) -> None:
    llm = FakeLlm()
    llm.result = {"sections": case["scripted"]}
    sections = generate(api, case, llm)
    by_name = {s["name"]: s for s in sections}

    for name in case["not_provided"]:
        assert by_name[name]["status"] == "NOT_PROVIDED", name
        assert by_name[name]["content"] is None, name
    for name in case["provided"]:
        assert by_name[name]["status"] == "PROVIDED", name
    shown = " ".join(str(s["content"] or "") for s in sections).lower()
    for word in case["forbidden"]:
        assert word.lower() not in shown, word
    # Ancrage : chaque section renseignée porte au moins une source retrouvée dans le texte.
    for section in sections:
        if section["status"] == "PROVIDED":
            assert section["sources"], section["name"]
            for source in section["sources"]:
                assert case["text"][source["start"] : source["end"]] == source["citation"]


@pytest.mark.parametrize("case", CASES, ids=[case["id"] for case in CASES])
def test_N16_output_follows_the_template_order_and_names(api: Api, case: dict[str, Any]) -> None:
    llm = FakeLlm()
    llm.result = {"sections": case["scripted"]}
    sections = generate(api, case, llm)
    template = load_templates(str(TEMPLATE_DIR))["clinical_note"]
    assert [s["name"] for s in sections] == [s.name for s in template.sections]


def test_N16_evaluation_set_covers_the_required_dimensions() -> None:
    ids = {case["id"] for case in CASES}
    assert {
        "missing_information",
        "prompt_injection",
        "sourced_negation",
        "unsourced_negation",
    } <= ids
    assert {"invented_medication_with_fake_citation", "invented_code"} <= ids
