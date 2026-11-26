import json

import httpx
import pytest
from fastapi.testclient import TestClient

from pr_reviewer.api.main import app, get_reviewer_service
from pr_reviewer.config import Settings
from pr_reviewer.schemas import MAX_DIFF_CHARS
from pr_reviewer.services.reviewer import ReviewerService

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


@pytest.fixture
def client():
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def test_review_endpoint_returns_validated_findings(client: TestClient) -> None:
    def provider_response(request: httpx.Request) -> httpx.Response:
        assert request.headers["Authorization"] == "Bearer test-key"
        request_payload = json.loads(request.content)
        assert request_payload["messages"][1]["content"] == json.dumps(
            {"diff": "diff --git a/cart.py b/cart.py"}
        )
        return httpx.Response(
            200,
            json={"choices": [{"message": {"content": json.dumps(VALID_REVIEW)}}]},
        )

    reviewer = ReviewerService(
        Settings(
            ai_api_key="test-key",
            ai_base_url="https://ai.example/v1",
            ai_model="test-model",
        ),
        transport=httpx.MockTransport(provider_response),
    )
    app.dependency_overrides[get_reviewer_service] = lambda: reviewer

    response = client.post("/reviews", json={"diff": "diff --git a/cart.py b/cart.py"})

    assert response.status_code == 200
    assert response.json() == VALID_REVIEW


def test_review_endpoint_requires_ai_configuration(client: TestClient) -> None:
    reviewer = ReviewerService(
        Settings(
            ai_api_key=None,
            ai_base_url="https://ai.example/v1",
            ai_model="test-model",
        )
    )
    app.dependency_overrides[get_reviewer_service] = lambda: reviewer

    response = client.post("/reviews", json={"diff": "diff --git a/cart.py b/cart.py"})

    assert response.status_code == 503
    assert "AI_API_KEY" in response.json()["detail"]


def test_review_endpoint_rejects_invalid_provider_output(client: TestClient) -> None:
    reviewer = ReviewerService(
        Settings(
            ai_api_key="test-key",
            ai_base_url="https://ai.example/v1",
            ai_model="test-model",
        ),
        transport=httpx.MockTransport(
            lambda _: httpx.Response(
                200,
                json={"choices": [{"message": {"content": '{"summary":"missing findings"}'}}]},
            )
        ),
    )
    app.dependency_overrides[get_reviewer_service] = lambda: reviewer

    response = client.post("/reviews", json={"diff": "diff --git a/cart.py b/cart.py"})

    assert response.status_code == 502
    assert "invalid format" in response.json()["detail"]


def test_review_endpoint_rejects_blank_and_oversized_diff(client: TestClient) -> None:
    blank_response = client.post("/reviews", json={"diff": "  \n"})
    oversized_response = client.post(
        "/reviews",
        json={"diff": "x" * (MAX_DIFF_CHARS + 1)},
    )

    assert blank_response.status_code == 422
    assert oversized_response.status_code == 422
