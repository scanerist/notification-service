from __future__ import annotations

from typing import Final

CELERY_QUEUE_NOTIFICATIONS: Final[str] = "notifications"
CELERY_TASK_SEND_NOTIFICATION: Final[str] = "notifications.send_notification"
