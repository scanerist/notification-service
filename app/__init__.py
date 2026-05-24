from __future__ import annotations

import logging
import sys

import structlog
from flask import Flask
from pydantic import ValidationError
from sqlalchemy.exc import SQLAlchemyError

from app.api.routes.health import health_bp
from app.api.routes.notifications import notifications_bp
from app.core.config import Settings, get_settings


def configure_logging(log_level: str) -> None:
    logging.basicConfig(format="%(message)s", stream=sys.stdout, level=log_level)
    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.processors.add_log_level,
            structlog.processors.TimeStamper(fmt="iso"),
            structlog.processors.JSONRenderer(),
        ],
        wrapper_class=structlog.make_filtering_bound_logger(getattr(logging, log_level.upper(), logging.INFO)),
        cache_logger_on_first_use=True,
    )


def create_app(settings: Settings | None = None) -> Flask:
    settings = settings or get_settings()
    configure_logging(settings.app.log_level)

    app = Flask(__name__)
    app.config.update(
        TESTING=settings.app.testing,
        DEBUG=settings.app.debug,
    )

    app.register_blueprint(health_bp)
    app.register_blueprint(notifications_bp, url_prefix="/api/v1/notifications")

    @app.errorhandler(ValidationError)
    def handle_validation_error(exc: ValidationError):
        return {"errors": exc.errors()}, 422

    @app.errorhandler(SQLAlchemyError)
    def handle_db_error(_exc: SQLAlchemyError):
        return {"error": "Database error"}, 500

    return app
