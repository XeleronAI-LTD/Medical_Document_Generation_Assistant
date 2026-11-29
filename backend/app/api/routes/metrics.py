from fastapi import APIRouter, Response
from prometheus_client import CONTENT_TYPE_LATEST

from app.core import metrics

router = APIRouter(tags=["system"])


@router.get("/metrics")
def prometheus_metrics() -> Response:
    """Route publique volontaire, lue par Prometheus sur le réseau interne (Caddy ne l'expose pas).
    Compteurs et durées seulement : aucune donnée patient (N-12)."""
    return Response(metrics.render(), media_type=CONTENT_TYPE_LATEST)
