from __future__ import annotations

from flask import Blueprint

health_bp = Blueprint("health", __name__)


@health_bp.get("/health")
def health_check():
    return {"status": "ok"}, 200
