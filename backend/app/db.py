"""AsyncEngine 与 AsyncSession factory。

使用 SQLite + aiosqlite。WAL 模式以减少页级写入时的锁竞争。
"""

from __future__ import annotations

from collections.abc import AsyncIterator

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase

from app.config import settings


class Base(DeclarativeBase):
    """所有 ORM 模型的基类。"""


engine = create_async_engine(
    settings.database_url,
    echo=False,
    future=True,
    # SQLite 需要在外线程中允许共享连接
    connect_args={"check_same_thread": False} if settings.database_url.startswith("sqlite") else {},
)


SessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autoflush=False,
)


async def init_db() -> None:
    """启动时建表(MVP 用 create_all,后续切到 Alembic)。"""
    # 启用 SQLite WAL
    if settings.database_url.startswith("sqlite"):
        async with engine.begin() as conn:
            await conn.exec_driver_sql("PRAGMA journal_mode=WAL;")
            await conn.exec_driver_sql("PRAGMA synchronous=NORMAL;")

    # 导入模型让 Base.metadata 知道它们
    from app import models  # noqa: F401

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


async def get_session() -> AsyncIterator[AsyncSession]:
    """FastAPI 依赖:每请求一个 session。"""
    async with SessionLocal() as session:
        yield session
