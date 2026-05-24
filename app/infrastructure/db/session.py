from __future__ import annotations

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

import structlog
from sqlalchemy import NullPool
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.core.config import get_settings

logger = structlog.get_logger(__name__)
settings = get_settings()

engine: AsyncEngine = create_async_engine(
    settings.postgres.async_dsn,
    poolclass=NullPool,
)
SessionFactory = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    autoflush=False,
    expire_on_commit=False,
)


@asynccontextmanager
async def session_scope() -> AsyncGenerator[AsyncSession]:
    session = SessionFactory()
    try:
        yield session
    except Exception:
        await session.rollback()
        logger.exception("session_rollback")
        raise
    finally:
        await session.close()
