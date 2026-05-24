from __future__ import annotations

import asyncio
import uuid

from app.domain.enums import NotificationStatus, NotificationType
from app.infrastructure.db import session as db_session_module
from app.infrastructure.db.repositories import NotificationsRepository
from app.workers.tasks import send_notification as task_module


def _create_notification(notification_type: NotificationType, recipient: str) -> uuid.UUID:
    async def _run() -> uuid.UUID:
        async with db_session_module.SessionFactory() as session:
            repo = NotificationsRepository(session)
            notification = repo.create(
                notification_type=notification_type,
                recipient=recipient,
                subject=None,
                message="Hello",
                channel_data=None,
            )
            await session.commit()
            await session.refresh(notification)
            return notification.id

    return asyncio.run(_run())


def _get_notification(notification_id: uuid.UUID):
    async def _run():
        async with db_session_module.SessionFactory() as session:
            return await NotificationsRepository(session).get_by_id(notification_id)

    return asyncio.run(_run())


def test_task_updates_notification_to_sent(app, monkeypatch) -> None:
    notification_id = _create_notification(NotificationType.EMAIL, "user@example.com")

    async def _noop(**kwargs) -> None:
        return None

    monkeypatch.setattr(task_module, "imitate_send", _noop)

    task_module.send_notification(str(notification_id))

    updated = _get_notification(notification_id)
    assert updated is not None
    assert updated.status == NotificationStatus.SENT
    assert updated.error_text is None


def test_task_updates_notification_to_failed_on_error(app, monkeypatch) -> None:
    notification_id = _create_notification(NotificationType.SMS, "+79991234567")

    async def _raise(**kwargs) -> None:
        raise RuntimeError("provider is unavailable")

    monkeypatch.setattr(task_module, "imitate_send", _raise)

    try:
        task_module.send_notification(str(notification_id))
    except RuntimeError:
        pass

    updated = _get_notification(notification_id)
    assert updated is not None
    assert updated.status == NotificationStatus.FAILED
    assert updated.error_text == "provider is unavailable"


def test_task_ignores_missing_notification(app) -> None:
    task_module.send_notification(str(uuid.uuid4()))
