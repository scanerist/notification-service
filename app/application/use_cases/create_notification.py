from __future__ import annotations

from dataclasses import dataclass

import structlog
from celery import Celery
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.schemas.notifications import NotificationCreateRequest, NotificationCreateResponse
from app.domain.constants import CELERY_QUEUE_NOTIFICATIONS, CELERY_TASK_SEND_NOTIFICATION
from app.domain.contracts import SendNotificationPayload
from app.domain.enums import NotificationStatus
from app.infrastructure.db.repositories import NotificationsRepository

logger = structlog.get_logger(__name__)


@dataclass(slots=True)
class CreateNotificationUseCase:
    session: AsyncSession
    celery_app: Celery

    async def execute(self, request: NotificationCreateRequest) -> NotificationCreateResponse:
        repo = NotificationsRepository(self.session)

        notification = repo.create(
            notification_type=request.type,
            recipient=request.recipient,
            subject=request.subject,
            message=request.message,
            channel_data=request.channel_data,
            status=NotificationStatus.QUEUED,
        )
        await self.session.commit()
        await self.session.refresh(notification)

        payload = SendNotificationPayload(notification_id=notification.id)
        self.celery_app.send_task(
            CELERY_TASK_SEND_NOTIFICATION,
            kwargs=payload.model_dump(mode="json"),
            queue=CELERY_QUEUE_NOTIFICATIONS,
        )

        logger.info("notification_queued", notification_id=str(notification.id), status=notification.status.value)

        return NotificationCreateResponse(id=notification.id, status=notification.status)
