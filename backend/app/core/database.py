from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker
from app.config import cfg

DATABASE_URL = cfg.database_url

engine = create_async_engine(DATABASE_URL, echo=True, future=True)
AsyncSessionLocal = sessionmaker(
    bind=engine, class_=AsyncSession, expire_on_commit=False
)

async def init_db():
    from app.models.email import Base
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
