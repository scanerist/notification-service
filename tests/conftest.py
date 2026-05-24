from __future__ import annotations

import asyncio
import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from sqlalchemy import NullPool
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app import create_app
from app.core.config import AppConfig, CeleryConfig, PostgresConfig, RedisConfig, Settings
from app.infrastructure.db import session as db_session_module
from app.infrastructure.db.models import Base
from app.workers.celery_app import celery_app
from app.workers.tasks import send_notification as send_notification_task


class TestPostgresConfig(PostgresConfig):
    @property
    def async_dsn(self) -> str:
        return "sqlite+aiosqlite:///:memory:"


@pytest.fixture()
def test_settings() -> Settings:
    return Settings(
        app=AppConfig(testing=True, debug=True, log_level="INFO"),
        postgres=TestPostgresConfig(),
        redis=RedisConfig(host="localhost"),
        celery=CeleryConfig(task_always_eager=True, task_eager_propagates=True),
    )


@pytest.fixture()
def app(test_settings: Settings, monkeypatch: pytest.MonkeyPatch, tmp_path):
    db_file = tmp_path / "test.db"
    test_dsn = f"sqlite+aiosqlite:///{db_file}"
    engine = create_async_engine(test_dsn, poolclass=NullPool)
    factory = async_sessionmaker(bind=engine, class_=AsyncSession, autoflush=False, expire_on_commit=False)

    monkeypatch.setattr(db_session_module, "engine", engine)
    monkeypatch.setattr(db_session_module, "SessionFactory", factory)
    monkeypatch.setattr(send_notification_task, "SessionFactory", factory)

    async def create_schema() -> None:
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

    asyncio.run(create_schema())

    celery_app.conf.update(task_always_eager=True, task_eager_propagates=True)
    flask_app = create_app(test_settings)

    yield flask_app

    async def drop_schema() -> None:
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.drop_all)
        await engine.dispose()

    asyncio.run(drop_schema())


@pytest.fixture()
def client(app):
    return app.test_client()
