from __future__ import annotations

from celery import Celery

from app.core.config import get_settings
from app.domain.constants import CELERY_QUEUE_NOTIFICATIONS

settings = get_settings()

celery_app = Celery(
    "notification_service",
    broker=settings.redis.broker_url,
    backend=settings.redis.result_backend_url,
    include=["app.workers.tasks.send_notification"],
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_always_eager=settings.celery.task_always_eager,
    task_eager_propagates=settings.celery.task_eager_propagates,
    worker_prefetch_multiplier=settings.celery.worker_prefetch_multiplier,
    task_time_limit=settings.celery.task_time_limit,
    task_soft_time_limit=settings.celery.task_soft_time_limit,
    task_routes={"notifications.send_notification": {"queue": CELERY_QUEUE_NOTIFICATIONS}},
)
