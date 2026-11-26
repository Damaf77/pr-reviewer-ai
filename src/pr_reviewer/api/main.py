import hmac
from typing import Annotated

import redis
from celery.exceptions import OperationalError
from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from pr_reviewer.config import Settings
from pr_reviewer.schemas import ReviewJob, ReviewRequest
from pr_reviewer.services.jobs import ReviewJobs, ReviewQueueUnavailable

app = FastAPI(
    title="PR Reviewer AI",
    version="0.2.0",
    docs_url=None,
    redoc_url=None,
)
bearer_scheme = HTTPBearer(auto_error=False)


def get_review_jobs() -> ReviewJobs:
    return ReviewJobs()


def require_api_key(
    credentials: Annotated[
        HTTPAuthorizationCredentials | None,
        Depends(bearer_scheme),
    ],
) -> None:
    expected_key = Settings.from_env().app_api_key
    if not expected_key:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="API access is not configured. Set APP_API_KEY.",
        )
    if credentials is None or not hmac.compare_digest(
        credentials.credentials.encode("utf-8"),
        expected_key.encode("utf-8"),
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="A valid bearer token is required.",
            headers={"WWW-Authenticate": "Bearer"},
        )


@app.get("/health")
def health_check() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/health/ready")
def readiness_check() -> dict[str, str]:
    settings = Settings.from_env()
    try:
        for url in (settings.redis_broker_url, settings.redis_result_backend):
            client = redis.Redis.from_url(url, socket_timeout=2)
            try:
                client.ping()
            finally:
                client.close()
    except (redis.RedisError, OperationalError) as error:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Review queue is unavailable.",
        ) from error
    return {"status": "ready"}


@app.post("/reviews", response_model=ReviewJob, status_code=status.HTTP_202_ACCEPTED)
def create_review(
    request: ReviewRequest,
    jobs: Annotated[ReviewJobs, Depends(get_review_jobs)],
    _: Annotated[None, Depends(require_api_key)],
) -> ReviewJob:
    max_diff_chars = Settings.from_env().max_diff_chars
    if len(request.diff) > max_diff_chars:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail=f"Diff exceeds the configured {max_diff_chars}-character limit.",
        )
    try:
        return jobs.submit(request.diff)
    except ReviewQueueUnavailable as error:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Review queue is unavailable. Please try again.",
        ) from error


@app.get("/reviews/{review_id}", response_model=ReviewJob)
def get_review(
    review_id: str,
    jobs: Annotated[ReviewJobs, Depends(get_review_jobs)],
    _: Annotated[None, Depends(require_api_key)],
) -> ReviewJob:
    try:
        return jobs.get(review_id)
    except ReviewQueueUnavailable as error:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Review queue is unavailable. Please try again.",
        ) from error
