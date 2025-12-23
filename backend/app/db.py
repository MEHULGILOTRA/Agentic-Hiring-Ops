"""
Database configuration and session management.
"""
from typing import AsyncGenerator
from sqlmodel import SQLModel
from sqlmodel.ext.asyncio.session import AsyncSession
from sqlalchemy.ext.asyncio import create_async_engine, AsyncEngine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import NullPool, StaticPool
from app.config import cfg
from app.core.logger import setup_logger

logger = setup_logger(__name__)

# -----------------------------
# Engine Configuration
# -----------------------------

def get_engine() -> AsyncEngine:
    """
    Create and configure the async database engine.
    
    Returns:
        Configured AsyncEngine instance
    """
    # Use NullPool for SQLite to avoid connection issues
    poolclass = StaticPool if "sqlite" in cfg.database_url else NullPool
    
    engine = create_async_engine(
        cfg.database_url,
        echo=False,
        future=True,
        poolclass=poolclass,
        connect_args={"check_same_thread": False} if "sqlite" in cfg.database_url else {}
    )
    
    logger.info(f"Database engine created for: {cfg.database_url.split('://')[ 0]}")
    return engine


engine = get_engine()

# -----------------------------
# Session Factory
# -----------------------------

AsyncSessionLocal = sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autoflush=False,
)

# -----------------------------
# Dependency for FastAPI
# -----------------------------

async def get_session() -> AsyncGenerator[AsyncSession, None]:
    """
    Dependency that provides a database session.
    
    Yields:
        AsyncSession instance
    """
    async with AsyncSessionLocal() as session:
        try:
            yield session
        except Exception as e:
            await session.rollback()
            logger.error(f"Session error: {e}")
            raise
        finally:
            await session.close()

# -----------------------------
# Database Initialization
# -----------------------------

async def init_db() -> None:
    """
    Initialize database by creating all tables.
    Should be called on application startup.
    """
    try:
        async with engine.begin() as conn:
            # Import all models to ensure they're registered
            from app import models  # noqa: F401
            
            await conn.run_sync(SQLModel.metadata.create_all)
        
        logger.info("Database initialized successfully")
    except Exception as e:
        logger.error(f"Database initialization failed: {e}")
        raise


async def close_db() -> None:
    """
    Close database connections.
    Should be called on application shutdown.
    """
    try:
        await engine.dispose()
        logger.info("Database connections closed")
    except Exception as e:
        logger.error(f"Error closing database: {e}")
        raise
