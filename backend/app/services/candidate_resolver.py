"""
Utility for resolving candidate references from text input.
"""
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from typing import Optional

from app.models import Candidate
from app.core.logger import setup_logger

logger = setup_logger(__name__)


async def find_candidate_from_text(
    session: AsyncSession,
    text: str
) -> Optional[Candidate]:
    """
    Find a candidate whose name appears in the user text.
    
    Performs a case-insensitive substring match against all candidate names.
    Returns the first matching candidate found.
    
    Args:
        session: Database session
        text: Text to search for candidate names
    
    Returns:
        Matching Candidate object, or None if no match found
    
    Example:
        >>> candidate = await find_candidate_from_text(session, "Tell me about John Doe")
        >>> print(candidate.name)  # "John Doe"
    """
    if not text or not text.strip():
        logger.debug("Empty text provided to find_candidate_from_text")
        return None
    
    text_lower = text.lower().strip()
    
    try:
        # Fetch all candidates
        result = await session.execute(select(Candidate))
        candidates = result.scalars().all()
        
        logger.debug(
            f"Searching for candidate match in text",
            extra={"candidate_count": len(candidates), "text_length": len(text)}
        )
        
        # Search for name matches
        for candidate in candidates:
            if not candidate.name:
                continue
            
            candidate_name_lower = candidate.name.lower()
            
            # Check for exact or partial match
            if candidate_name_lower in text_lower:
                logger.info(
                    f"Candidate matched from text: {candidate.name}",
                    extra={"candidate_id": candidate.id}
                )
                return candidate
        
        logger.debug("No candidate match found in text")
        return None
        
    except Exception as e:
        logger.error(f"Error in find_candidate_from_text: {e}")
        return None


async def find_candidate_by_email(
    session: AsyncSession,
    email: str
) -> Optional[Candidate]:
    """
    Find a candidate by exact email match.
    
    Args:
        session: Database session
        email: Email address to search for
    
    Returns:
        Matching Candidate object, or None if not found
    """
    if not email or not email.strip():
        return None
    
    email_lower = email.lower().strip()
    
    try:
        statement = select(Candidate).where(
            Candidate.email.ilike(email_lower)
        )
        
        result = await session.execute(statement)
        candidate = result.scalar_one_or_none()
        
        if candidate:
            logger.info(
                f"Candidate found by email: {candidate.name}",
                extra={"candidate_id": candidate.id, "email": email_lower}
            )
        else:
            logger.debug(f"No candidate found with email: {email_lower}")
        
        return candidate
        
    except Exception as e:
        logger.error(f"Error in find_candidate_by_email: {e}")
        return None


async def find_candidates_by_keyword(
    session: AsyncSession,
    keyword: str,
    limit: int = 10
) -> list[Candidate]:
    """
    Find candidates whose names or resumes contain a keyword.
    
    Args:
        session: Database session
        keyword: Keyword to search for
        limit: Maximum number of results
    
    Returns:
        List of matching Candidate objects
    """
    if not keyword or not keyword.strip():
        return []
    
    keyword_lower = keyword.lower().strip()
    
    try:
        # Search in both name and resume_text
        statement = (
            select(Candidate)
            .where(
                (Candidate.name.ilike(f"%{keyword_lower}%")) |
                (Candidate.resume_text.ilike(f"%{keyword_lower}%"))
            )
            .limit(limit)
        )
        
        result = await session.execute(statement)
        candidates = result.scalars().all()
        
        logger.info(
            f"Found {len(candidates)} candidates matching keyword",
            extra={"keyword": keyword, "count": len(candidates)}
        )
        
        return list(candidates)
        
    except Exception as e:
        logger.error(f"Error in find_candidates_by_keyword: {e}")
        return []
