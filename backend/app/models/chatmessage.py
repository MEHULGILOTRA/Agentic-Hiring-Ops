from pydantic import BaseModel
from typing import Optional


class ChatMessage(BaseModel):
    message: str
    candidate_id: Optional[int] = None
