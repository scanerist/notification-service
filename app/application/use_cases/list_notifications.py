from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy.ext.asyncio import AsyncSession

from app.api.schemas.common import PageMeta
from app.api.schemas.notifications import NotificationListItem, NotificationListResponse
from app.domain.enums import NotificationStatus
from app.infrastructure.db.repositories import NotificationsRepository


@dataclass(slots=True)
class ListNotificationsUseCase:
    session: AsyncSession

    async def execute(
        self,
        *,
        status: NotificationStatus | None,
        limit: int,
        offset: int,
    ) -> NotificationListResponse:
        items, total = await NotificationsRepository(self.session).list_all(
            status=status,
            limit=limit,
            offset=offset,
        )
        return NotificationListResponse(
            items=[
                NotificationListItem(
                    id=item.id,
                    status=item.status,
                    error=item.error_text,
                    created_at=item.created_at,
                    updated_at=item.updated_at,
                )
                for item in items
            ],
            meta=PageMeta(total=total, limit=limit, offset=offset),
        )
