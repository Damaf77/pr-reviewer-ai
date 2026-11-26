# PR Reviewer AI

An AI-assisted pull request reviewer. Paste a Git diff into the Streamlit app
to receive prioritized, actionable findings from an OpenAI-compatible chat
completion API.

## Requirements

- Python 3.12
- An API key for the AI provider (OpenAI-compatible `/chat/completions` endpoint)

## Setup on Windows PowerShell

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
Copy-Item .env.example .env
```

Edit `.env` and set `AI_API_KEY`. `AI_BASE_URL` and `AI_MODEL` can be changed
for another compatible provider. The key stays on the backend; the diff is sent
to the configured provider for analysis. Do not submit secrets or code you are
not authorized to share.

If PowerShell blocks activation, run commands using the virtual environment's
Python directly, for example:

```powershell
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
```

## Run locally

Open two terminals and activate the virtual environment in each.

Terminal 1 — API:

```powershell
uvicorn pr_reviewer.api.main:app --reload
```

The health endpoint is available at <http://127.0.0.1:8000/health> and the API
docs at <http://127.0.0.1:8000/docs>.

Terminal 2 — UI:

```powershell
streamlit run src\pr_reviewer\ui\streamlit_app.py
```

The UI starts with a sample diff. Replace it with a Git diff and select
**Tinjau perubahan**.

## Quality checks

```powershell
pytest
ruff check src tests
ruff format --check src tests
```

The `.env` file is local-only. Do not commit API keys, credentials, or private
repository data.

## Product plan

1. **MVP (implemented):** paste a diff, request a review, and show validated
   findings with severity, location, explanation, and a suggested fix.
2. **Quality:** build a small set of representative diffs, measure useful
   findings and false positives, and refine prompts and output validation.
3. **Portfolio readiness:** improve loading/error states, add screenshots and a
   short demo, then deploy with secrets outside Git, usage limits, and access
   controls to prevent unauthorized API usage.
4. **GitHub integration:** add read-only pull request import only after the
   manual-diff workflow is reliable; document permissions and data handling.

The reviewer does not execute submitted code and AI findings should be checked
by a developer before being acted on.
