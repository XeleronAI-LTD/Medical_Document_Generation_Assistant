"""N-11 : un test par cas de défaillance (message sûr, aucune trace), N-05 et N-06 de base."""

import pytest

from app.api.deps import get_llm_provider
from tests.conftest import CANARY, Api
from tests.test_generation_jalon4 import FakeLlm, _validated

TRACE_MARKERS = ("Traceback", 'File "', "Exception", "sqlalchemy", "psycopg")


def _no_trace(text: str) -> None:
    assert CANARY not in text
    for marker in TRACE_MARKERS:
        assert marker not in text


def _generate(api: Api, consultation_id: str, headers: dict[str, str] | None = None) -> object:
    return api.client.post(
        f"/consultations/{consultation_id}/documents",
        json={"documentType": "clinical_note"},
        headers=headers or api.headers(),
    )


def test_N11_llm_unavailable_gives_a_safe_message(api: Api) -> None:
    llm = FakeLlm()
    llm.error = RuntimeError(f"upstream down {CANARY}")
    api.app.dependency_overrides[get_llm_provider] = lambda: llm
    response = _generate(api, _validated(api))
    assert response.status_code == 503  # type: ignore[attr-defined]
    assert response.json() == {"detail": "llm_unavailable"}  # type: ignore[attr-defined]
    _no_trace(response.text)  # type: ignore[attr-defined]


def test_N11_malformed_llm_output_gives_a_safe_message(api: Api) -> None:
    llm = FakeLlm()
    llm.result = {"sections": "not a list"}
    api.app.dependency_overrides[get_llm_provider] = lambda: llm
    response = _generate(api, _validated(api))
    assert response.status_code == 502  # type: ignore[attr-defined]
    assert response.json() == {"detail": "malformed_generation"}  # type: ignore[attr-defined]
    _no_trace(response.text)  # type: ignore[attr-defined]


def test_N11_access_to_another_clinicians_consultation_is_refused_without_detail(
    api: Api,
) -> None:
    consultation_id = _validated(api)
    other = api.headers(subject="user-b")
    response = api.client.get(f"/consultations/{consultation_id}", headers=other)
    assert response.status_code == 404
    assert response.json() == {"detail": "not_found"}
    _no_trace(response.text)


def test_N11_unauthenticated_access_is_refused_without_detail(api: Api) -> None:
    response = api.client.get("/consultations")
    assert response.status_code == 401
    _no_trace(response.text)


def test_N11_invalid_file_gives_a_stable_code(api: Api) -> None:
    response = api.client.post(
        "/consultations",
        files={"file": ("superbill.pdf", b"not a pdf at all " + CANARY.encode())},
        headers=api.headers(),
    )
    assert 400 <= response.status_code < 500
    assert set(response.json()) == {"detail"}
    _no_trace(response.text)


def test_N05_session_cookie_alone_never_authenticates(api: Api) -> None:
    api.client.cookies.set("access_token", api.token())
    response = api.client.get("/consultations")
    assert response.status_code == 401
    assert "set-cookie" not in response.headers


@pytest.mark.parametrize("origin", ["https://evil.example", "null"])
def test_N05_cross_origin_requests_get_no_cors_grant(api: Api, origin: str) -> None:
    response = api.client.options(
        "/consultations",
        headers={"Origin": origin, "Access-Control-Request-Method": "POST"},
    )
    assert "access-control-allow-origin" not in response.headers
    simple = api.client.get("/consultations", headers={"Origin": origin, **api.headers()})
    assert "access-control-allow-origin" not in simple.headers


def test_N06_script_in_consultation_text_is_returned_as_inert_json(api: Api) -> None:
    consultation_id = _validated(api)
    payload = "<script>alert(1)</script><img src=x onerror=alert(1)>"
    saved = api.client.put(
        f"/consultations/{consultation_id}/text", json={"text": payload}, headers=api.headers()
    )
    assert saved.status_code == 200
    detail = api.client.get(f"/consultations/{consultation_id}", headers=api.headers())
    assert detail.headers["content-type"].startswith("application/json")
    assert detail.json()["consultation_text"] == payload
