# XeleronAI – Medical Document Generation Assistant

An MVP assistant that generates **draft medical documents**, which require **human review and approval** before export. Internship project, 2026.

> ⚠️ **Synthetic data only.** This MVP must not be used in a clinical setting or receive real patient data.

## Table of Contents

- [Features](#features)
- [User Workflow](#user-workflow)
- [Architecture](#architecture)
- [Tech Stack](#tech-stack)
- [Quick Start](#quick-start)
- [Configuration](#configuration)
- [AI Models](#ai-models)
- [Monitoring](#monitoring)
- [Development and Testing](#development-and-testing)
- [CI/CD](#cicd)
- [Security and Data Retention](#security-and-data-retention)
- [Troubleshooting](#troubleshooting)
- [Milestones](#milestones)
- [Known Limitations](#known-limitations)
- [Possible Future Enhancements](#possible-future-enhancements)
## Features

| Area | Description |
|---|---|
| Identity | OIDC sign-in (PKCE), mandatory TOTP, `clinician` role |
| Superbill | PDF or image upload, extraction (text layer, then OCR for scans), deterministic parsing and validation, ICD-10-CM FY2026 table |
| Generation | Consultation text input, document type selection, YAML templates, citation anchoring, AI output validation |
| Review | Immutable versions, review, rejection, regeneration, rollback, approval |
| Export | PDF of the approved document and separate provenance report, with traced exports |
| Data | Consultation deletion, scheduled purge |
| Operations | Structured logging, append-only audit, metrics and dashboard |

## User Workflow

1. Sign in with your password and a TOTP code.
2. Create a consultation and upload the Superbill.
3. Check and validate the extracted information.
4. Enter the consultation text and choose the document type.
5. Generate the draft.
6. Review it, then edit, reject or regenerate it if needed.
7. Mark it as reviewed, then approve it.
8. Export the PDF and, if needed, the provenance report.

## Architecture

A containerized modular monolith ([ADR 0001](docs/adr/0001-monolithe-modulaire-et-depot.md)).

```mermaid
flowchart TB
    U["Clinician<br/>Web browser"] -->|HTTPS| C

    subgraph DC["Docker Compose"]
        C["Caddy<br/>HTTPS reverse proxy"] --> APP["XeleronIA application<br/>React UI + FastAPI REST API<br/>(modular monolith)"]
        APP --> DATA["Data and identity<br/>PostgreSQL, file storage, Keycloak"]
        MON["Monitoring<br/>structlog, Prometheus, Grafana"] -.- APP
    end

    APP --> SERV["Interchangeable services<br/>OCR: Docling<br/>LLM: Gemini or local gpt-oss"]
```

This is a simplified view. AI Scribe and FHIR export are planned future additions, outside the MVP. The local gpt-oss mode is not validated yet. Encryption at rest must be provided by the host.

| Path | Purpose |
|---|---|
| `backend/app/domain` | Business rules with no external dependencies, injectable UTC clock |
| `backend/app/ports` | Contracts: `OcrProvider`, `LlmProvider`, `IdentityProvider`, `TranscriptIngestion`, `DocumentExporter` |
| `backend/app/adapters` | Implementations (database, providers) |
| `backend/app/api` | HTTP routes; the API is the single contract |
| `backend/app/core` | Configuration, logs, errors |
| `backend/app/templates` | YAML document templates |
| `backend/app/pdf` | HTML (Jinja2) templates for the clinical PDF and the provenance report |
| `frontend/` | React, Vite and TypeScript interface, served by Caddy |
| `deploy/` | Caddy (TLS, request size limit, security headers, proxy), Keycloak realm, Grafana |
| `e2e/` | Playwright end-to-end tests |
| `docs/` | Specifications, milestones, decisions and operations |

## Tech Stack

- **Backend:** Python 3.12, FastAPI, Pydantic v2, SQLAlchemy, Alembic, structlog
- **Frontend:** React, Vite, TypeScript
- **Data and identity:** PostgreSQL 16, Keycloak 26
- **Documents and AI:** Docling, Tesseract, WeasyPrint, Gemini, Ollama (local profile)
- **Operations:** Docker Compose, Caddy, Prometheus, Grafana, GitHub Actions

## Quick Start

### Prerequisites

- Git
- Docker with Docker Compose (Docker Desktop on Windows)
- A Gemini API key, for generation
- A TOTP authenticator app
- A stable Internet connection: the first build downloads large dependencies
- Estimated sizing: at least 8 GB of RAM and 4 vCPUs (excluding the local model)

Python and Node are only needed for development outside Docker.

### 1. Get the project

```bash
git clone https://github.com/ouissal-jouhari/Medical_Document_Generation_Assistant.git
cd Medical_Document_Generation_Assistant
```

### 2. Create the configuration

```bash
cp .env.example .env
```

`cp` also works in PowerShell. Do not run this command if a `.env` file already exists: it would overwrite it.

In `.env`, **before the first launch**:

- replace all `change-me-...` values, as well as `KC_TEST_USER_TOTP_SECRET`;
- set `GEMINI_API_KEY` and check that `LLM_PROVIDER=gemini`.

Passwords may only contain letters, digits and hyphens. Never commit `.env`.

### 3. Start the application

```bash
docker compose up -d --build
docker compose ps
```

Wait until `db`, `keycloak` and `backend` are `healthy`, and `web` is running.

Open **https://localhost**. Caddy uses a local certificate, so your browser may show a warning. Only accept this exception for your own local instance.

> Ports 80 and 443 listen on all network interfaces. Avoid running the application on an untrusted network.

### 4. Sign in with the test account

- **Username:** `clinicien-test`
- **Password:** the value of `KC_TEST_USER_PASSWORD`
- **TOTP:** convert the value of `KC_TEST_USER_TOTP_SECRET` to base32, replacing `<secret>`:

```bash
docker compose exec backend python -c "import base64;print(base64.b32encode(b'<secret>').decode())"
```

Add the result to your authenticator app (manual entry: time-based, SHA1, 6 digits, 30 seconds). Never share the secret or the result. The command may remain in your terminal history, so only use it for the test account.

This account is for testing. It must be changed or removed outside of testing.

### 5. Stop the application

```bash
docker compose --profile monitoring stop
```

Data is preserved. `docker compose down -v` **deletes the volumes** and their data.

## Configuration

See [`.env.example`](.env.example) for the full template.

| Variables | Purpose |
|---|---|
| `APP_ENV`, `SITE_ADDRESS`, `SITE_URL` | Environment and site address |
| `MAX_REQUEST_BYTES` | Maximum request size (51 MiB in the example) |
| `LOG_RETENTION_DAYS` | Log retention |
| `LLM_PROVIDER`, `LLM_MODEL`, `LLM_FALLBACK_MODELS` | Generation provider and models |
| `GEMINI_API_KEY` | Gemini key (secret) |
| `LLM_TIMEOUT_SECONDS`, `LLM_TOTAL_TIMEOUT_SECONDS` | Timeout per call and per generation |
| `OLLAMA_BASE_URL`, `OLLAMA_MODEL` | Local profile |
| `CLINIC_*` | Clinic details, frozen into each approved document |
| `POSTGRES_*`, `APP_DB_PASSWORD`, `PURGE_DB_PASSWORD` | Database and roles |
| `RETENTION_*` | Data purge |
| `KEYCLOAK_*`, `KC_TEST_USER_*` | Identity and test account |
| `GRAFANA_ADMIN_PASSWORD` | Grafana administration |

## AI Models

### Gemini (development and demo)

Set `LLM_PROVIDER=gemini` and `GEMINI_API_KEY`. Input data is sent to an external service: use synthetic data only and check the API terms of use ([ADR 0010](docs/adr/0010-gemini-generation.md)).

### gpt-oss via Ollama (local profile, not validated)

The application is designed to support a local model, so that the text processed by the AI stays within your own infrastructure ([ADR 0011](docs/adr/0011-ollama-profil-local-gpt-oss.md)).

> **This mode has not been tested with a real model because of limited resources.** The procedure below still needs to be validated.

In `.env`:

```dotenv
LLM_PROVIDER=ollama
OLLAMA_MODEL=gpt-oss:20b
```

`gpt-oss:20b` is the Ollama name of the model. The project default is still `gpt-oss-20b`, so set this variable explicitly.

```bash
docker compose --profile local up -d --build
docker compose --profile local exec ollama ollama pull gpt-oss:20b
```

Expect significant hardware and disk space requirements. A local model alone does not secure the whole application.

## Monitoring

```bash
docker compose --profile monitoring up -d
```

- **Grafana:** http://localhost:3000 (accessible from the host machine only), username `admin`. Set `GRAFANA_ADMIN_PASSWORD` before the first launch.
- **Prometheus:** internal Docker network. In Grafana, go to **Explore → Prometheus**; the `up` query should return `1` for `xeleron-backend`.

The "XeleronIA – vue d'ensemble" (overview) dashboard shows average and p95 durations per stage, failures and state changes. Its titles are in French. Metrics collection and the dashboard have been checked locally.

## Development and Testing

Prerequisites: Python 3.12, [uv](https://docs.astral.sh/uv/), Node 22 and Docker. The commands in each block start from the project root.

### Backend

```bash
cd backend
uv sync
uv run pytest
uv run ruff check .
uv run mypy
uv run bandit -r app -c pyproject.toml
```

To run it outside a container (the required services and environment variables must be available):

```bash
uv run uvicorn app.api.main:app --reload
```

### Frontend

```bash
cd frontend
npm ci
npm run lint
npm run build
npm run dev
```

### Specific tests

| Test | Requirements and command |
|---|---|
| Database permissions (F-21) | Set `TEST_DATABASE_URL` to a **test** PostgreSQL server, with an account that can create databases. Skipped locally without this variable; they fail in CI without it. |
| Real PDF rendering | WeasyPrint and Pango (`libpango-1.0-0`, `libpangoft2-1.0-0`). Skipped locally if missing, mandatory in CI. |
| Docling OCR | In `backend`: `uv sync --extra ocr`, then `RUN_DOCLING_TESTS=1 uv run pytest tests/test_docling_integration.py -s` |
| Live Gemini | In `backend`: `RUN_LIVE_LLM_TESTS=1 GEMINI_API_KEY=... uv run pytest -s tests/test_live_gemini_evaluation.py` |
| Synthetic fixtures | In `backend`: `uv run python ../scripts/make_superbill_fixtures.py` |

The `VARIABLE=value command` syntax is for Bash. In PowerShell, first set the variable with `$env:VARIABLE="value"`.

### End-to-end

With the Docker Compose stack running and the test account configured:

```bash
cd e2e
npm install
npx playwright install chromium
npx playwright test
```

### AI evaluation

The `backend/eval/cases.json` dataset is replayed offline in CI (`tests/test_eval_set.py`, N-17). The `evaluation` workflow runs it against Gemini: manually, nightly, or as a blocking step before PROD-demo.

Tests carry the ID of the requirement they cover (for example `test_N08_...`). The canary test `tests/test_n08_canary.py` checks that no test patient data appears in logs or errors.

## CI/CD

GitHub Actions ([ADR 0002](docs/adr/0002-ci-github-actions-ghcr.md)):

| Stage | Description |
|---|---|
| Quality | Ruff, mypy, pytest, ESLint |
| Security | Bandit, Gitleaks, Trivy |
| OCR | Docling tests |
| Smoke | Starts the stack and checks `/api/health` (N-15) |
| Images | Build and publish to GHCR |
| DEV | Deployment from `main` once the host is configured and deployment is enabled |
| PROD-demo | `deploy-prod-demo` workflow, triggered manually on a `v*` tag |

To enable DEV: set the `DEV_HOST`, `DEV_USER` and `DEV_SSH_KEY` secrets and the `DEV_DEPLOY_ENABLED=true` variable. The demo uses the `PROD_*` secrets.

## Security and Data Retention

- The API verifies the token signature and the `acr` authentication level.
- The audit log is append-only, enforced by PostgreSQL permissions. The scheduled purge uses a separate role, `xeleron_purge`.
- Consultations are purged after 90 days and audit records after 1 year. These are MVP values, to be adapted to the organization's rules.
- PDF export makes no external requests.
- **Encryption at rest:** it is not provided by the application. The volumes (`pgdata`, `storage`, `logs`) must be on a host-encrypted disk. On Linux, `lsblk -o NAME,TYPE,MOUNTPOINT` should show the `/var/lib/docker` mount point under a `crypt` device.

The [HIPAA controls mapping](docs/hipaa-controles.md) is not a compliance certification.

## Troubleshooting

| Problem | What to try |
|---|---|
| Download failure during the build | Check the network, VPN or proxy, then run `docker compose build backend` |
| Page unreachable | `docker compose ps`, then `docker compose logs --tail=100 web backend keycloak` |
| `.env` change not applied | `docker compose up -d` recreates the affected services |
| Database or test account password unchanged | Existing volumes keep their initial values; an existing realm is not re-imported |
| TOTP code rejected | Sync your clock, check the base32 conversion, wait for the next code |
| File upload rejected | Check the format, page count and `MAX_REQUEST_BYTES` |

Mask secrets and sensitive data before sharing logs.

**Accepted Superbills:** PDF of up to 3 pages, or a PNG/JPG/JPEG image, up to 50 MB.

## Milestones

This summary is based on the project history.

| Milestone | Main content |
|---|---|
| 1 | Foundation: modular monolith, Docker Compose, PostgreSQL, CI (DEV deployment deferred) |
| 2 | Identity, MFA, roles and audit |
| 3 | Superbill upload and extraction, screens E-02 to E-04 |
| 4 | Consultation text and generation, screen E-05 |
| 5 | Review, versions and approval, screen E-06 |
| 6 | PDF export, provenance, deletion and retention, screen E-07 |
| 7 | AI evaluation, end-to-end tests and observability |

Remaining gaps are listed below.

## Known Limitations

| ID | Limitation |
|---|---|
| L-01 | The Superbill schema was validated on a synthetic sample; it must be revalidated on a real anonymized Superbill before any deployment |
| L-04 | Viewing a document is not recorded in the audit log; the emergency access procedure is documented but not implemented |
| L-07 | A direct identifier in the consultation text is not removed automatically |
| L-08 | Provenance is not printed in the exported PDF; it is visible during review and in the separate report |
| N-01 | The 20 s target is not guaranteed (Gemini calls took 26 to 124 s during evaluation); see [`docs/mesures/`](docs/mesures/) |
| N-02 | Extraction duration is not linked to generation duration |
| N-17 | The live invention counter has not been run on Gemini; the "zero invented allergies or medications" result applies to the offline dataset |
| Local AI | gpt-oss via Ollama has not been tested with a real model |
| Deployment | PROD-demo is not deployed |

## Possible Future Enhancements

Not implemented in this MVP:

- **AI Scribe**
- **FHIR format export**

The ports-and-adapters separation is intended to make future changes easier. These features will require new development.


## Author

**Ouissal Jouhari** – Computer Engineering student, ENIAD Berkane.
