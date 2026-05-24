from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.api.schemas.notifications import NotificationRead
from app.infrastructure.db.repositories import NotificationsRepository


@dataclass(slots=True)
class GetNotificationUseCase:
    session: AsyncSession

    async def execute(self, notification_id: UUID) -> NotificationRead | None:
        notification = await NotificationsRepository(self.session).get_by_id(notification_id)
        if notification is None:
            return None
        return NotificationRead(
            id=notification.id,
            status=notification.status,
            error=notification.error_text,
        )
