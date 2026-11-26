import asyncio

from celery import Task

from pr_reviewer.celery_app import celery_app
from pr_reviewer.config import Settings
from pr_reviewer.services.reviewer import (
    ReviewerService,
    ReviewProviderTemporaryError,
    ReviewProviderTimeout,
)


@celery_app.task(
    bind=True,
    name="pr_reviewer.review_diff",
    autoretry_for=(ReviewProviderTemporaryError, ReviewProviderTimeout),
    retry_backoff=True,
    retry_backoff_max=60,
    retry_jitter=True,
    max_retries=3,
    acks_late=True,
    reject_on_worker_lost=True,
    soft_time_limit=360,
    time_limit=420,
)
def review_diff_task(task: Task, diff: str) -> dict[str, object]:
    result = asyncio.run(ReviewerService(Settings.from_env()).review_large_diff(diff))
    return result.model_dump(mode="json")
