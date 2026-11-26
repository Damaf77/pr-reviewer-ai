from typing import Protocol

from celery.exceptions import OperationalError
from pydantic import ValidationError
from redis.exceptions import RedisError

from pr_reviewer.celery_app import celery_app
from pr_reviewer.schemas import ReviewJob, ReviewResult
from pr_reviewer.tasks import review_diff_task


class ReviewQueueUnavailable(Exception):
    """Raised when the Redis-backed review queue cannot be reached."""


class SubmittedTask(Protocol):
    id: str


class ReviewTask(Protocol):
    def apply_async(self, args: list[str]) -> SubmittedTask: ...


class AsyncTaskResult(Protocol):
    state: str
    result: object


class ReviewResultBackend(Protocol):
    def AsyncResult(self, task_id: str) -> AsyncTaskResult: ...


class ReviewJobs:
    def __init__(
        self,
        task: ReviewTask = review_diff_task,
        result_backend: ReviewResultBackend = celery_app,
    ) -> None:
        self._task = task
        self._result_backend = result_backend

    def submit(self, diff: str) -> ReviewJob:
        try:
            result = self._task.apply_async(args=[diff])
        except (OperationalError, RedisError) as error:
            raise ReviewQueueUnavailable from error
        return ReviewJob(review_id=result.id, status="queued")

    def get(self, review_id: str) -> ReviewJob:
        try:
            result = self._result_backend.AsyncResult(review_id)
            state = result.state
            if state in {"PENDING", "RECEIVED", "RETRY"}:
                return ReviewJob(review_id=review_id, status="queued")
            if state == "STARTED":
                return ReviewJob(review_id=review_id, status="running")
            if state == "SUCCESS":
                return ReviewJob(
                    review_id=review_id,
                    status="completed",
                    result=ReviewResult.model_validate(result.result),
                )
            return ReviewJob(
                review_id=review_id,
                status="failed",
                error="Review failed. Check the API/worker logs and try again.",
            )
        except (OperationalError, RedisError) as error:
            raise ReviewQueueUnavailable from error
        except ValidationError:
            return ReviewJob(
                review_id=review_id,
                status="failed",
                error="Review worker returned an invalid result. Please try again.",
            )
