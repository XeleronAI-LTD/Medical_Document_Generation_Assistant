"""Métriques Prometheus (N-12) : durées par étape, échecs par étape, changements d'état.

Aucune étiquette ne porte de donnée patient : seulement des noms d'étape et d'état fixes.
"""

from prometheus_client import CollectorRegistry, Counter, Histogram, generate_latest

REGISTRY = CollectorRegistry()

STAGES = ("extraction", "llm", "validation", "total")

STAGE_DURATION = Histogram(
    "xeleron_stage_duration_seconds",
    "Durée par étape (extraction, llm, validation, total).",
    ["stage"],
    buckets=(0.5, 1, 2, 5, 10, 20, 40, 80, 150, 300),
    registry=REGISTRY,
)
STAGE_FAILURES = Counter(
    "xeleron_stage_failures_total",
    "Échecs par étape.",
    ["stage", "reason"],
    registry=REGISTRY,
)
STATE_CHANGES = Counter(
    "xeleron_state_changes_total",
    "Changements d'état des consultations et des documents.",
    ["entity", "state"],
    registry=REGISTRY,
)


def observe(stage: str, seconds: float) -> None:
    STAGE_DURATION.labels(stage=stage).observe(seconds)


def failure(stage: str, reason: str) -> None:
    STAGE_FAILURES.labels(stage=stage, reason=reason).inc()


def state_change(entity: str, state: str) -> None:
    STATE_CHANGES.labels(entity=entity, state=state).inc()


def render() -> bytes:
    return generate_latest(REGISTRY)
