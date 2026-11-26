import asyncio
import json

import httpx
import pytest
from fastapi.testclient import TestClient

from pr_reviewer.api.main import app, get_review_jobs
from pr_reviewer.config import Settings
from pr_reviewer.schemas import ReviewResult
from pr_reviewer.services.jobs import ReviewJobs
from pr_reviewer.services.reviewer import (
    ReviewerService,
    ReviewProviderError,
    ReviewProviderTemporaryError,
)

VALID_REVIEW = {
    "summary": "The change has one potential issue.",
    "findings": [
        {
            "file_path": "cart.py",
            "line": 2,
            "severity": "medium",
            "title": "Negative indexes are accepted",
            "explanation": "A negative index returns an item from the end of the list.",
            "suggestion": "Reject negative indexes or document this behavior.",
        }
    ],
}
TEST_API_KEY = "test-app-key-123456789012345678901234567890"


class FakeTask:
    def __init__(self) -> None:
        self.submitted_diff: str | None = None

    def apply_async(self, args: list[str]) -> object:
        self.submitted_diff = args[0]
        return type("Submitted", (), {"id": "test-review-id"})()


class FakeResultBackend:
    def __init__(self, state: str, result: object = None) -> None:
        self.state = state
        self.result = result

    def AsyncResult(self, task_id: str) -> object:
        assert task_id == "test-review-id"
        return type("Result", (), {"state": self.state, "result": self.result})()


@pytest.fixture
def client(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("APP_API_KEY", TEST_API_KEY)
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def test_review_endpoint_requires_bearer_token(client: TestClient) -> None:
    response = client.post("/reviews", json={"diff": "diff --git a/cart.py"})

    assert response.status_code == 401


def test_review_endpoint_requires_api_key_configuration(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("APP_API_KEY")

    response = client.post(
        "/reviews",
        headers={"Authorization": f"Bearer {TEST_API_KEY}"},
        json={"diff": "diff --git a/cart.py"},
    )

    assert response.status_code == 503


def test_settings_reject_short_api_keys() -> None:
    with pytest.raises(ValueError, match="at least 32 characters"):
        Settings(
            ai_api_key=None,
            ai_base_url="https://ai.example/v1",
            ai_model="test-model",
            app_api_key="too-short",
        )


def test_review_endpoint_queues_review_and_returns_job_id(client: TestClient) -> None:
    task = FakeTask()
    app.dependency_overrides[get_review_jobs] = lambda: ReviewJobs(
        task=task,
        result_backend=FakeResultBackend("PENDING"),
    )

    response = client.post(
        "/reviews",
        headers={"Authorization": f"Bearer {TEST_API_KEY}"},
        json={"diff": "diff --git a/cart.py"},
    )

    assert response.status_code == 202
    assert response.json() == {
        "review_id": "test-review-id",
        "status": "queued",
        "result": None,
        "error": None,
    }
    assert task.submitted_diff == "diff --git a/cart.py"


def test_review_status_returns_validated_completed_result(client: TestClient) -> None:
    app.dependency_overrides[get_review_jobs] = lambda: ReviewJobs(
        task=FakeTask(),
        result_backend=FakeResultBackend("SUCCESS", VALID_REVIEW),
    )

    response = client.get(
        "/reviews/test-review-id",
        headers={"Authorization": f"Bearer {TEST_API_KEY}"},
    )

    assert response.status_code == 200
    assert response.json()["status"] == "completed"
    assert response.json()["result"] == VALID_REVIEW


def test_review_endpoint_rejects_blank_and_oversized_diff(client: TestClient) -> None:
    headers = {"Authorization": f"Bearer {TEST_API_KEY}"}
    blank_response = client.post("/reviews", headers=headers, json={"diff": "  \n"})
    oversized_response = client.post(
        "/reviews",
        headers=headers,
        json={"diff": "x" * 150_001},
    )

    assert blank_response.status_code == 422
    assert oversized_response.status_code == 422


def test_review_endpoint_enforces_configured_diff_limit(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("MAX_DIFF_CHARS", "20")

    response = client.post(
        "/reviews",
        headers={"Authorization": f"Bearer {TEST_API_KEY}"},
        json={"diff": "x" * 21},
    )

    assert response.status_code == 413


def test_review_jobs_report_failed_tasks_without_exposing_worker_error() -> None:
    jobs = ReviewJobs(
        task=FakeTask(),
        result_backend=FakeResultBackend("FAILURE", RuntimeError("secret details")),
    )

    result = jobs.get("test-review-id")

    assert result.status == "failed"
    assert "secret details" not in (result.error or "")


def test_review_result_schema_rejects_unexpected_fields() -> None:
    invalid_result = {
        **VALID_REVIEW,
        "provider_response": "should not leak into public response",
    }

    with pytest.raises(ValueError):
        ReviewResult.model_validate(invalid_result)


def test_large_review_splits_diff_and_deduplicates_findings() -> None:
    calls = 0

    def provider_response(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        payload = json.loads(request.content)
        assert payload["max_tokens"] == 3000
        return httpx.Response(
            200,
            json={"choices": [{"message": {"content": json.dumps(VALID_REVIEW)}}]},
        )

    settings = Settings(
        ai_api_key="test-key",
        ai_base_url="https://ai.example/v1",
        ai_model="test-model",
        review_chunk_chars=256,
        review_chunk_concurrency=2,
    )
    service = ReviewerService(settings, transport=httpx.MockTransport(provider_response))
    diff = "diff --git a/cart.py b/cart.py\n--- a/cart.py\n+++ b/cart.py\n@@ -1 +1 @@\n" + "".join(
        f"+value_{index} = '{'x' * 40}'\n" for index in range(12)
    )

    result = asyncio.run(service.review_large_diff(diff))

    assert calls > 1
    assert len(result.findings) == 1
    assert f"Reviewed {calls} diff sections" in result.summary


@pytest.mark.parametrize(
    ("status_code", "error_type"),
    [
        (429, ReviewProviderTemporaryError),
        (503, ReviewProviderTemporaryError),
        (400, ReviewProviderError),
    ],
)
def test_provider_errors_are_classified_for_retry(
    status_code: int,
    error_type: type[Exception],
) -> None:
    service = ReviewerService(
        Settings(
            ai_api_key="test-key",
            ai_base_url="https://ai.example/v1",
            ai_model="test-model",
        ),
        transport=httpx.MockTransport(lambda _: httpx.Response(status_code)),
    )

    with pytest.raises(error_type):
        asyncio.run(service.review_diff("diff --git a/cart.py"))
