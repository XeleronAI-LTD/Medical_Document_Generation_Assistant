# XeleronIA – Medical Document Generation Assistant

MVP d'assistant de génération de documents médicaux (projet de stage 2026). Données synthétiques uniquement.
Spécifications : [docs/SRS.md](docs/SRS.md) · Plan : [docs/JALONS.md](docs/JALONS.md) · Avancement : [docs/PROGRESS.md](docs/PROGRESS.md) · Décisions : [docs/adr/](docs/adr/)

## Architecture
Monolithe modulaire conteneurisé (ADR 0001) :
- `backend/` – Python 3.12, FastAPI, Pydantic v2, SQLAlchemy, Alembic, structlog.
  - `app/domain` : règles métier, aucune dépendance externe ; horloge injectable en UTC.
  - `app/ports` : `OcrProvider`, `LlmProvider`, `IdentityProvider`, `TranscriptIngestion`, `DocumentExporter`.
  - `app/adapters` : implémentations (base de données, fournisseurs).
  - `app/api` : routes HTTP (l'API est le contrat unique) ; `app/core` : configuration, logs, erreurs.
  - `app/templates` : templates de documents en YAML ; `app/pdf` : modèles HTML (Jinja2) du PDF clinique et du rapport de provenance.
- `frontend/` – React, Vite, TypeScript ; image servie par Caddy.
- `deploy/Caddyfile` – TLS, limite de taille des requêtes, en-têtes de sécurité, proxy `/api` vers le backend.
- `docker-compose.yml` – `db` (PostgreSQL), `keycloak` (OIDC + MFA, realm dans `deploy/keycloak/`), `backend`, `web` (Caddy + frontend), `ollama` (profil `local` seulement).
- Documents : versions immuables, revue (relu, rejet, régénération, rollback) et approbation figée avec instantané des coordonnées de la clinique (`CLINIC_*`, ADR 0017, 0018).
- Export : PDF du document approuvé (WeasyPrint, en-tête et pied de page de la clinique sur chaque page, aucune requête externe), rapport de provenance séparé, chaque export tracé (ADR 0019, 0020). Conservation : purge planifiée à 90 jours (consultations) et 1 an (audit, rôle `xeleron_purge`), `RETENTION_*` et `PURGE_DATABASE_URL` (ADR 0021).
- Identité : connexion OIDC (PKCE) avec TOTP obligatoire ; l'API vérifie la signature du jeton et le niveau `acr` (ADR 0004, 0005). Audit en ajout seul garanti par les droits PostgreSQL (ADR 0006).

## Installation (développement)
Prérequis : Python 3.12 et [uv](https://docs.astral.sh/uv/), Node 22, Docker.
```bash
cp .env.example .env            # puis remplacer les valeurs d'exemple
cd backend && uv sync           # dépendances backend
cd ../frontend && npm ci        # dépendances frontend
```

## Lancement
```bash
docker compose up -d --build                 # déploiement hébergé (sans Ollama)
docker compose --profile local up -d --build # poste local avec Ollama
```
Application : https://localhost (certificat interne de Caddy). Hors conteneur : `uv run uvicorn app.api.main:app --reload` (backend) et `npm run dev` (frontend).

## Tests et qualité
```bash
cd backend && uv run pytest && uv run ruff check . && uv run mypy && uv run bandit -r app -c pyproject.toml
cd frontend && npm run lint && npm run build
```
Superbills : PDF de 3 pages au maximum ou une image png/jpg/jpeg, 50 Mo au maximum (ADR 0009). L'extraction lit la couche texte du PDF, puis Docling sur CPU pour les scans (ADR 0007) ; Docling est un extra : `uv sync --extra ocr`, puis `RUN_DOCLING_TESTS=1 uv run pytest tests/test_docling_integration.py -s`. Les jeux de test synthétiques se régénèrent avec `uv run python ../scripts/make_superbill_fixtures.py`.
Les tests de droits de base (F-21) ont besoin de PostgreSQL : définir `TEST_DATABASE_URL` (ex. `postgresql+psycopg://postgres:motdepasse@localhost:5432/postgres`, un compte pouvant créer des bases). Sans cette variable ils sont ignorés en local et échouent en CI.
Les tests de rendu PDF réel ont besoin de WeasyPrint et de Pango (`libpango-1.0-0`, `libpangoft2-1.0-0`) : ignorés s'ils manquent en local, obligatoires en CI.
Utilisateur de test Keycloak : `clinicien-test`, mot de passe `KC_TEST_USER_PASSWORD`. Le secret TOTP brut est `KC_TEST_USER_TOTP_SECRET` ; à saisir dans une application TOTP en base32 (`python -c "import base64;print(base64.b32encode(b'<secret>').decode())"`).
Les tests portent l'ID de l'exigence couverte (ex. `test_N08_...`). Le test canari (`tests/test_n08_canary.py`) vérifie qu'aucune donnée patient n'apparaît dans les logs ni dans les erreurs.

## CI/CD (ADR 0002)
GitHub Actions : qualité (ruff, mypy, pytest, eslint), sécurité (bandit, gitleaks, Trivy), build et publication des images dans GHCR, déploiement DEV automatique sur `main`. PROD-démo : workflow `deploy-prod-demo` lancé à la main sur un tag `v*`.
Le job `smoke` démarre la pile complète et sonde `/api/health` (N-15).
Déploiement DEV : dès que l'hôte existe, définir les secrets `DEV_HOST`, `DEV_USER`, `DEV_SSH_KEY` et la variable de dépôt `DEV_DEPLOY_ENABLED=true` (`PROD_*` pour la démo).

## Chiffrement au repos (ADR 0003)
Les volumes Docker (`pgdata`, `storage`, `logs`) doivent résider sur un disque chiffré par l'hôte. Vérification sur l'hôte Linux : `lsblk -o NAME,TYPE,MOUNTPOINT` doit montrer le point de montage de `/var/lib/docker` sous un périphérique de type `crypt`.

## Évaluation IA, tests de bout en bout et observabilité
- Jeu d'évaluation : `backend/eval/cases.json`, rejoué hors ligne à chaque CI (`tests/test_eval_set.py`, N-17) et sur Gemini par le workflow `evaluation` (manuel, nocturne, ou bloquant avant PROD-démo ; ADR 0022, 0024). Rejeu local : `RUN_LIVE_LLM_TESTS=1 GEMINI_API_KEY=... uv run pytest -s tests/test_live_gemini_evaluation.py`.
- Bout en bout : `e2e/` (Playwright, utilisateur TOTP de test) contre la pile Compose : `cd e2e && npm install && npx playwright install chromium && npx playwright test`.
- Métriques : `/metrics` (réseau interne), profil `docker compose --profile monitoring up -d` (Prometheus, Grafana sur 127.0.0.1:3000 ; ADR 0023).
- Déploiement et runbook : [docs/deploiement-et-exploitation.md](docs/deploiement-et-exploitation.md). Index des décisions : [docs/adr/README.md](docs/adr/README.md). Contrôles HIPAA : [docs/hipaa-controles.md](docs/hipaa-controles.md).

## Limites connues
- **L-01** : le schéma de la Superbill est validé sur un exemple synthétique ; il doit être revalidé sur une Superbill réelle anonymisée avant tout déploiement.
- **L-04** : la consultation d'un document n'est pas tracée par l'audit ; la procédure d'accès d'urgence est documentée mais non développée.
- **L-07** : le texte de consultation peut contenir un identifiant direct que le système ne retire pas automatiquement.
- **L-08** : la provenance n'est pas imprimée dans le PDF exporté ; elle est en revue et dans le rapport séparé.
- N-01 : l'objectif de 20 s n'est pas garanti ; les durées mesurées sont dans `docs/mesures/`.
