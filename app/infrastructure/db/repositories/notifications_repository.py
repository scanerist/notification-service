from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.enums import NotificationStatus, NotificationType
from app.infrastructure.db.models.notification import Notification


@dataclass(slots=True)
class NotificationsRepository:
    session: AsyncSession

    def create(
        self,
        *,
        notification_type: NotificationType,
        recipient: str,
        subject: str | None,
        message: str,
        channel_data: dict | None,
        status: NotificationStatus = NotificationStatus.QUEUED,
    ) -> Notification:
        notification = Notification(
            type=notification_type,
            recipient=recipient,
            subject=subject,
            message=message,
            channel_data=channel_data,
            status=status,
        )
        self.session.add(notification)
        return notification

    async def get_by_id(self, notification_id: UUID) -> Notification | None:
        return await self.session.get(Notification, notification_id)

    async def list_all(
        self,
        *,
        status: NotificationStatus | None,
        limit: int,
        offset: int,
    ) -> tuple[list[Notification], int]:
        stmt = select(Notification)
        count_stmt = select(func.count(Notification.id))

        if status is not None:
            stmt = stmt.where(Notification.status == status)
            count_stmt = count_stmt.where(Notification.status == status)

        stmt = stmt.order_by(Notification.created_at.desc()).limit(limit).offset(offset)

        items = list((await self.session.execute(stmt)).scalars().all())
        total = int((await self.session.execute(count_stmt)).scalar_one())
        return items, total

    def update_status(
        self,
        *,
        notification: Notification,
        status: NotificationStatus,
        error_text: str | None = None,
    ) -> Notification:
        notification.status = status
        notification.error_text = error_text
        self.session.add(notification)
        return notification
