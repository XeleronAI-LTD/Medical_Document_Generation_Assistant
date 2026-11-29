"""N-12 : métriques Prometheus (durées par étape, échecs par étape, changements d'état)."""

import json
from pathlib import Path

from prometheus_client.parser import text_string_to_metric_families

from app.api.deps import get_llm_provider
from app.core import metrics
from tests.conftest import CANARY, Api
from tests.test_generation_jalon4 import FakeLlm, _validated


def _samples(api: Api) -> dict[str, float]:
    body = api.client.get("/metrics").text
    out: dict[str, float] = {}
    for family in text_string_to_metric_families(body):
        for sample in family.samples:
            label = ",".join(f"{k}={v}" for k, v in sorted(sample.labels.items()))
            out[f"{sample.name}{{{label}}}"] = sample.value
    return out


def test_N12_metrics_route_exposes_stage_durations_failures_and_state_changes(api: Api) -> None:
    before = _samples(api)
    llm = FakeLlm()
    llm.result = {"sections": []}
    api.app.dependency_overrides[get_llm_provider] = lambda: llm
    consultation_id = _validated(api)
    api.client.post(
        f"/consultations/{consultation_id}/documents",
        json={"documentType": "clinical_note"},
        headers=api.headers(),
    )
    llm.error = RuntimeError("down")
    api.client.post(
        f"/consultations/{consultation_id}/documents",
        json={"documentType": "clinical_note"},
        headers=api.headers(),
    )
    after = _samples(api)

    def grew(key: str) -> bool:
        return after.get(key, 0) > before.get(key, 0)

    for stage in metrics.STAGES:
        assert grew(f"xeleron_stage_duration_seconds_count{{stage={stage}}}"), stage
    assert grew("xeleron_stage_failures_total{reason=LlmUnavailable,stage=llm}")
    assert grew("xeleron_state_changes_total{entity=consultation,state=validated}")
    assert grew("xeleron_state_changes_total{entity=document,state=under_review}")


def test_N12_metrics_carry_no_patient_data(api: Api) -> None:
    api.ocr.text = f"Patient Name: {CANARY}"
    api.client.post(
        "/consultations",
        files={"file": ("superbill.pdf", b"%PDF-1.4")},
        headers=api.headers(),
    )
    assert CANARY not in api.client.get("/metrics").text


def test_N02_the_four_durations_are_logged_and_joined_by_consultation_id(
    api: Api, log_dir: Path
) -> None:
    llm = FakeLlm()
    llm.result = {"sections": []}
    api.app.dependency_overrides[get_llm_provider] = lambda: llm
    consultation_id = _validated(api)
    api.client.post(
        f"/consultations/{consultation_id}/documents",
        json={"documentType": "clinical_note"},
        headers=api.headers(),
    )
    events = [
        json.loads(line)
        for path in log_dir.glob("xeleron.log*")
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.startswith("{")
    ]
    extraction = next(e for e in events if e["event"] == "extraction_timed")
    generation = next(e for e in events if e["event"] == "generation_timed")
    assert extraction["consultation_id"] == generation["consultation_id"] == consultation_id
    assert {"extraction_ms"} <= extraction.keys()
    assert {"llm_ms", "validation_ms", "total_ms"} <= generation.keys()
