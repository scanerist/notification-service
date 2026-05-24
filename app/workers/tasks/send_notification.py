from __future__ import annotations

import asyncio
from uuid import UUID

import structlog

from app.domain.constants import CELERY_TASK_SEND_NOTIFICATION
from app.domain.enums import NotificationStatus
from app.infrastructure.db.repositories import NotificationsRepository
from app.infrastructure.db.session import SessionFactory
from app.workers.celery_app import celery_app

logger = structlog.get_logger(__name__)


async def imitate_send(*, channel: str, recipient: str, message: str) -> None:
    await asyncio.sleep(0.2)
    logger.info("notification_provider_sent", channel=channel, recipient=recipient, message_size=len(message))


async def _process(notification_id: str) -> None:
    logger.info("worker_task_received", notification_id=notification_id)
    parsed_id = UUID(notification_id)

    async with SessionFactory() as session:
        repo = NotificationsRepository(session)
        try:
            notification = await repo.get_by_id(parsed_id)
            if notification is None:
                logger.error("notification_not_found", notification_id=notification_id)
                return

            await imitate_send(
                channel=notification.type.value,
                recipient=notification.recipient,
                message=notification.message,
            )

            repo.update_status(notification=notification, status=NotificationStatus.SENT, error_text=None)
            await session.commit()
            logger.info("notification_sent", notification_id=notification_id)

        except Exception as exc:
            await session.rollback()
            try:
                notification = await repo.get_by_id(parsed_id)
                if notification is not None:
                    repo.update_status(
                        notification=notification,
                        status=NotificationStatus.FAILED,
                        error_text=str(exc),
                    )
                    await session.commit()
            except Exception:
                logger.exception("notification_failed_status_persist_error", notification_id=notification_id)
            logger.error("notification_failed", notification_id=notification_id, error=str(exc))
            raise


@celery_app.task(name=CELERY_TASK_SEND_NOTIFICATION)
def send_notification(notification_id: str) -> None:
    asyncio.run(_process(notification_id))
