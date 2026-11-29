# ADR 0023 – Observabilité : Prometheus, un tableau Grafana, profil `monitoring`

## Décision
- `app/core/metrics.py` (prometheus-client, registre dédié) : histogramme des durées par étape
  (`extraction`, `llm`, `validation`, `total`), compteur d'échecs par étape et raison, compteur de
  changements d'état (consultation : parsed, validated ; document : under_review, approved).
- Les étiquettes sont des valeurs fixes : jamais de donnée patient (N-12). La route `/metrics` est publique
  volontaire dans le réseau interne ; Caddy répond 404 sur `/api/metrics`.
- Logs N-02 : `extraction_timed` (au dépôt) et `generation_timed` (LLM, contrôle, total) portent le même
  `consultation_id` ; les quatre durées d'une génération se joignent par cet identifiant.
- Prometheus et Grafana sont des services du profil `monitoring` ; le tableau `xeleron-overview` et la
  source de données sont provisionnés par fichiers. Grafana n'écoute que sur 127.0.0.1.
