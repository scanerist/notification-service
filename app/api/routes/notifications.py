from __future__ import annotations

from uuid import UUID

import structlog
from flask import Blueprint, request
from pydantic import ValidationError

from app.api.schemas.notifications import NotificationCreateRequest
from app.application.use_cases import CreateNotificationUseCase, GetNotificationUseCase, ListNotificationsUseCase
from app.domain.enums import NotificationStatus
from app.infrastructure.db.session import session_scope
from app.workers.celery_app import celery_app

notifications_bp = Blueprint("notifications", __name__)
logger = structlog.get_logger(__name__)


@notifications_bp.post("")
async def create_notification():
    raw_payload = request.get_json(silent=True) or {}
    logger.info("http_create_notification_received")

    try:
        payload = NotificationCreateRequest.model_validate(raw_payload)
    except ValidationError as exc:
        return {"errors": exc.errors()}, 422

    async with session_scope() as session:
        use_case = CreateNotificationUseCase(session=session, celery_app=celery_app)
        result = await use_case.execute(payload)
    return result.model_dump(mode="json"), 201


@notifications_bp.get("/<uuid:notification_id>")
async def get_notification(notification_id: UUID):
    async with session_scope() as session:
        result = await GetNotificationUseCase(session=session).execute(notification_id)
    if result is None:
        return {"error": "Notification not found"}, 404
    return result.model_dump(mode="json"), 200


@notifications_bp.get("")
async def list_notifications():
    raw_status = request.args.get("status")
    try:
        status = NotificationStatus(raw_status) if raw_status else None
    except ValueError:
        valid = ", ".join(s.value for s in NotificationStatus)
        return {"error": f"invalid status, must be one of: {valid}"}, 400
    limit = request.args.get("limit", default=20, type=int)
    offset = request.args.get("offset", default=0, type=int)

    if limit < 1 or limit > 100:
        return {"error": "limit must be between 1 and 100"}, 400
    if offset < 0:
        return {"error": "offset must be greater than or equal to 0"}, 400

    async with session_scope() as session:
        result = await ListNotificationsUseCase(session=session).execute(status=status, limit=limit, offset=offset)
    return result.model_dump(mode="json"), 200
