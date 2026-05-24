from __future__ import annotations

import pytest
from pydantic import ValidationError

from app.api.schemas.notifications import NotificationCreateRequest


def test_valid_email_payload() -> None:
    payload = NotificationCreateRequest.model_validate(
        {"type": "email", "recipient": "user@example.com", "message": "Hello"}
    )
    assert payload.recipient == "user@example.com"


def test_invalid_email_payload() -> None:
    with pytest.raises(ValidationError):
        NotificationCreateRequest.model_validate({"type": "email", "recipient": "bad-email", "message": "Hello"})


def test_valid_sms_payload() -> None:
    payload = NotificationCreateRequest.model_validate({"type": "sms", "recipient": "+79991234567", "message": "Hello"})
    assert payload.recipient == "+79991234567"


def test_invalid_sms_payload() -> None:
    with pytest.raises(ValidationError):
        NotificationCreateRequest.model_validate({"type": "sms", "recipient": "123", "message": "Hello"})


def test_valid_telegram_payload() -> None:
    payload = NotificationCreateRequest.model_validate(
        {"type": "telegram", "recipient": "@username", "message": "Hello"}
    )
    assert payload.recipient == "@username"
