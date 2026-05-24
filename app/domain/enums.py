from __future__ import annotations

from enum import StrEnum


class NotificationType(StrEnum):
    EMAIL = "email"
    TELEGRAM = "telegram"
    SMS = "sms"


class NotificationStatus(StrEnum):
    PENDING = "pending"
    QUEUED = "queued"
    SENT = "sent"
    FAILED = "failed"
