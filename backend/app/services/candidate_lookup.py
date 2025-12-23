import re
from typing import Optional
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.models import Candidate


async def find_candidate_from_text(
    session: AsyncSession,
    user_text: str,
) -> Optional[Candidate]:
    """
    Extracts possible candidate name from user text
    and resolves it against the DB.
    """

    # Normalize user input
    text = user_text.lower()

    # Fetch all candidates (small N, safe for now)
    result = await session.execute(select(Candidate))
    candidates = result.scalars().all()

    for candidate in candidates:
        name = candidate.name.lower()

        # full name match or partial match
        if name in text:
            return candidate

        # split name (first / last)
        for part in name.split():
            if len(part) > 2 and part in text:
                return candidate

    return None
