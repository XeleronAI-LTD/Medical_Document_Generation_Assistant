"""N-03 : 10 requêtes concurrentes, sans seuil imposé (aucune erreur serveur attendue)."""

import time
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.adapters.db import Base
from app.api.deps import get_llm_provider, get_session
from tests.conftest import Api
from tests.test_generation_jalon4 import FakeLlm, _validated

CONCURRENT = 10


def test_N03_ten_concurrent_generations_complete_without_server_error(
    api: Api, tmp_path: Path
) -> None:
    # Base sur fichier, une connexion par requête : la connexion unique de la fixture ne
    # représente pas des requêtes concurrentes.
    engine = create_engine(f"sqlite:///{tmp_path / 'n03.db'}", connect_args={"timeout": 30})
    Base.metadata.create_all(engine)
    factory = sessionmaker(engine, expire_on_commit=False)

    def own_session() -> Iterator[Session]:
        with factory() as session:
            try:
                yield session
                session.commit()
            except Exception:
                session.rollback()
                raise

    api.app.dependency_overrides[get_session] = own_session
    llm = FakeLlm()
    llm.result = {
        "sections": [
            {
                "name": "Subjective",
                "status": "PROVIDED",
                "content": "Cough.",
                "citations": ["Patient reports a cough."],
            }
        ]
    }
    api.app.dependency_overrides[get_llm_provider] = lambda: llm
    ids = [_validated(api) for _ in range(CONCURRENT)]
    for consultation_id in ids:
        api.client.put(
            f"/consultations/{consultation_id}/text",
            json={"text": "Patient reports a cough."},
            headers=api.headers(),
        )

    def generate(consultation_id: str) -> int:
        response = api.client.post(
            f"/consultations/{consultation_id}/documents",
            json={"documentType": "clinical_note"},
            headers=api.headers(),
        )
        return int(response.status_code)

    started = time.monotonic()
    with ThreadPoolExecutor(max_workers=CONCURRENT) as pool:
        statuses = list(pool.map(generate, ids))
    elapsed = time.monotonic() - started
    print(f"N03 {CONCURRENT} requêtes concurrentes en {elapsed:.2f} s : {sorted(statuses)}")
    assert all(status < 500 for status in statuses)
    assert statuses.count(201) == CONCURRENT
