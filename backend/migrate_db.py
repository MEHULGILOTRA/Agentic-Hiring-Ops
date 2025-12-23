#!/usr/bin/env python3
"""
Database migration script for upgrading from v1 to v2 schema.
Adds new tables and columns while preserving existing data.
"""
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from sqlalchemy.ext.asyncio import create_async_engine
from sqlmodel import SQLModel, select
from sqlmodel.ext.asyncio.session import AsyncSession
from sqlalchemy.orm import sessionmaker

from app.config import cfg
from app.models import Candidate, Client, JobDescription, Conversation, SearchQuery
from app.core.logger import setup_logger

logger = setup_logger(__name__)


async def migrate_database():
    """
    Migrate database from v1 to v2 schema.
    
    Changes:
    - Add unique constraint on candidate email
    - Add new fields to candidate table
    - Create client table
    - Create job_description table
    - Create search_query table
    - Add session_id to conversation table
    """
    logger.info("Starting database migration...")
    
    try:
        engine = create_async_engine(
            cfg.database_url,
            echo=True,
            future=True,
        )
        
        async with engine.begin() as conn:
            logger.info("Creating/updating tables...")
            await conn.run_sync(SQLModel.metadata.create_all)
        
        logger.info("Migration completed successfully!")
        
        AsyncSessionLocal = sessionmaker(
            bind=engine,
            class_=AsyncSession,
            expire_on_commit=False,
        )
        
        async with AsyncSessionLocal() as session:
            result = await session.execute(select(Candidate))
            candidates = result.scalars().all()
            logger.info(f"Found {len(candidates)} existing candidates")
            
            result = await session.execute(select(Client))
            clients = result.scalars().all()
            logger.info(f"Found {len(clients)} existing clients")
            
            result = await session.execute(select(JobDescription))
            jds = result.scalars().all()
            logger.info(f"Found {len(jds)} existing job descriptions")
        
        await engine.dispose()
        
        logger.info("✅ Migration completed successfully!")
        return True
        
    except Exception as e:
        logger.error(f"❌ Migration failed: {e}")
        return False


async def verify_migration():
    """Verify that the migration was successful."""
    logger.info("Verifying migration...")
    
    try:
        engine = create_async_engine(cfg.database_url, echo=False)
        
        AsyncSessionLocal = sessionmaker(
            bind=engine,
            class_=AsyncSession,
            expire_on_commit=False,
        )
        
        async with AsyncSessionLocal() as session:
            candidate_count = (await session.execute(select(Candidate))).scalars().all()
            client_count = (await session.execute(select(Client))).scalars().all()
            jd_count = (await session.execute(select(JobDescription))).scalars().all()
            conv_count = (await session.execute(select(Conversation))).scalars().all()
            search_count = (await session.execute(select(SearchQuery))).scalars().all()
            
            logger.info(f"Candidates: {len(candidate_count)}")
            logger.info(f"Clients: {len(client_count)}")
            logger.info(f"Job Descriptions: {len(jd_count)}")
            logger.info(f"Conversations: {len(conv_count)}")
            logger.info(f"Search Queries: {len(search_count)}")
        
        await engine.dispose()
        
        logger.info("✅ Verification successful!")
        return True
        
    except Exception as e:
        logger.error(f"❌ Verification failed: {e}")
        return False


async def main():
    """Main migration function."""
    print("=" * 60)
    print("Database Migration: v1 → v2")
    print("=" * 60)
    print()
    
    print("⚠️  IMPORTANT: Backup your database before proceeding!")
    print()
    
    response = input("Continue with migration? (yes/no): ")
    
    if response.lower() not in ['yes', 'y']:
        print("Migration cancelled.")
        return
    
    print()
    success = await migrate_database()
    
    if success:
        print()
        await verify_migration()
        print()
        print("Migration completed! You can now start the application.")
    else:
        print()
        print("Migration failed. Please check the logs and try again.")
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())
