# PR Reviewer AI

An AI-assisted pull request reviewer. Paste a Git diff into the Streamlit app
to receive prioritized, actionable findings from an OpenAI-compatible chat
completion API. Reviews run as background jobs so API requests stay responsive
while workers process long diffs.

## Requirements

- Python 3.12
- Docker Desktop with Docker Compose
- An API key for an OpenAI-compatible `/chat/completions` endpoint

## Setup on Windows PowerShell

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
```

Edit `.env` and set `AI_API_KEY`. Generate a unique `APP_API_KEY` for protecting
the API, for example:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(32))"
```

`AI_BASE_URL` and `AI_MODEL` can be changed for another compatible provider.
The AI key stays on the backend; submitted diffs are sent to the configured
provider for analysis. Do not submit secrets or code you are not authorized to
share.

If PowerShell blocks activation, run commands using the virtual environment's
Python directly, for example:

```powershell
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
```

## Run the scalable stack

Start Redis, the API, background workers, and the UI:

```powershell
docker compose up --build
```

Open <http://localhost:8501>. The app starts with a sample diff. Replace it
with a Git diff and select **Tinjau perubahan**. The API liveness and readiness
checks are available at `/health` and `/health/ready`.

Scale the background workers horizontally:

```powershell
docker compose up --build --scale worker=3 -d
```

Redis stores queued diffs and review results. Results expire after one hour;
queued diffs are persisted on the Redis volume. Do not send secrets, and back
up or replace this volume with a managed Redis service before production use.

## Architecture and operating limits

- FastAPI validates and authenticates requests, then returns a job ID quickly.
- Celery workers consume jobs from Redis; transient AI provider failures retry
  with exponential backoff.
- Large diffs (up to 150,000 characters by default) are split into bounded
  chunks and reviewed with configurable concurrency.
- Streamlit polls job status without holding the submission request open.
- Findings are validated, de-duplicated, severity-sorted, and capped at 100.
- `APP_API_KEY` must be at least 32 characters and is a shared service token.
This is appropriate for a private
  portfolio demo; add user authentication, per-user quotas/rate limits, and a
  managed Redis deployment before exposing the service publicly.

## Quality checks

```powershell
pytest
ruff check src tests
ruff format --check src tests
```

The `.env` file is local-only. Do not commit API keys, credentials, or private
repository data.

## Product plan

1. **Implemented:** asynchronous reviews, chunking, job status UI, API token
   protection, retries, Docker Compose, and worker scaling.
2. **Public launch:** add user identity, per-user quotas and rate limiting,
   managed Redis, secret management, and provider cost monitoring.
3. **Product quality:** evaluate a representative diff set, measure false
   positives, and improve review prompts and result usefulness.
4. **GitHub integration:** add read-only pull request import after the manual
   workflow is reliable; scope permissions and data handling carefully.

The reviewer does not execute submitted code and AI findings should be checked
by a developer before being acted on.
