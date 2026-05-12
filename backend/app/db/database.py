"""
db/database.py — Async SQLAlchemy setup.
"""
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from app.config import get_settings
from app.models.connection import Base
import app.models.scan_result   # noqa: F401
import app.models.rule_pack     # noqa: F401
import app.models.note          # noqa: F401
import app.models.user          # noqa: F401

settings = get_settings()
engine = create_async_engine(settings.database_url, echo=settings.is_development)
SessionLocal = async_sessionmaker(engine, expire_on_commit=False)


async def init_db():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


async def get_db() -> AsyncSession:
    async with SessionLocal() as session:
        yield session
