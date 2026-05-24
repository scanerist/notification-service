from __future__ import annotations

import re
from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import EmailStr, Field, TypeAdapter, field_validator, model_validator

from app.api.schemas.common import APIModel, PaginatedResponse
from app.domain.enums import NotificationStatus, NotificationType

PHONE_RE = re.compile(r"^\+?[1-9]\d{7,14}$")
TELEGRAM_RE = re.compile(r"^(@[A-Za-z0-9_]{5,32}|-?\d{5,20})$")


class NotificationCreateRequest(APIModel):
    type: NotificationType
    recipient: str = Field(min_length=1, max_length=255)
    subject: str | None = Field(default=None, max_length=255)
    message: str = Field(min_length=1)
    channel_data: dict[str, Any] | None = None

    @field_validator("recipient")
    @classmethod
    def strip_recipient(cls, value: str) -> str:
        return value.strip()

    @model_validator(mode="after")
    def validate_recipient_by_type(self) -> NotificationCreateRequest:
        if self.type == NotificationType.EMAIL:
            TypeAdapter(EmailStr).validate_python(self.recipient)

        if self.type == NotificationType.SMS and not PHONE_RE.match(self.recipient):
            raise ValueError("SMS recipient must be a valid E.164 phone number")

        if self.type == NotificationType.TELEGRAM and not TELEGRAM_RE.match(self.recipient):
            raise ValueError("Telegram recipient must be @username or numeric chat_id")

        return self


class NotificationCreateResponse(APIModel):
    id: UUID
    status: NotificationStatus


class NotificationRead(APIModel):
    id: UUID
    status: NotificationStatus
    error: str | None = None


class NotificationListItem(APIModel):
    id: UUID
    status: NotificationStatus
    error: str | None = None
    created_at: datetime
    updated_at: datetime


class NotificationListResponse(PaginatedResponse[NotificationListItem]):
    pass
