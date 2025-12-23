from sqlmodel import SQLModel, Field, Relationship, Column, Index, String, Text
from typing import Optional, TYPE_CHECKING
from datetime import datetime

if TYPE_CHECKING:
    from .candidate import Candidate

class Conversation(SQLModel, table=True):
    __tablename__ = "conversations"
    __table_args__ = (
        Index("idx_conversation_candidate_id", "candidate_id"),
        Index("idx_conversation_session_id", "session_id"),
        Index("idx_conversation_created_at", "created_at"),
    )
    
    id: Optional[int] = Field(default=None, primary_key=True)
    candidate_id: Optional[int] = Field(default=None, foreign_key="candidates.id")
    session_id: str = Field(sa_column=Column(String(100), nullable=False))
    user_message: str = Field(sa_column=Column(Text, nullable=False))
    agent_response: Optional[str] = Field(default=None, sa_column=Column(Text))
    context: Optional[str] = Field(default=None, sa_column=Column(Text))
    created_at: datetime = Field(default_factory=datetime.utcnow)
    
    candidate: Optional["Candidate"] = Relationship(back_populates="conversations")