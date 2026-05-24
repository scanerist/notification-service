from __future__ import annotations

from uuid import UUID

from pydantic import BaseModel, ConfigDict


class SendNotificationPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    notification_id: UUID
