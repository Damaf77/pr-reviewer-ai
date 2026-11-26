import os

from celery import Celery

from pr_reviewer.config import Settings

settings = Settings.from_env()

celery_app = Celery(
    "pr_reviewer",
    broker=settings.redis_broker_url,
    backend=settings.redis_result_backend,
    include=["pr_reviewer.tasks"],
)
celery_app.conf.update(
    accept_content=["json"],
    broker_connection_retry_on_startup=True,
    result_expires=3_600,
    result_serializer="json",
    task_acks_late=True,
    task_default_delivery_mode="persistent",
    task_publish_retry=False,
    task_serializer="json",
    task_track_started=True,
    task_reject_on_worker_lost=True,
    worker_concurrency=int(os.getenv("CELERY_WORKER_CONCURRENCY", "2")),
    worker_prefetch_multiplier=1,
)
