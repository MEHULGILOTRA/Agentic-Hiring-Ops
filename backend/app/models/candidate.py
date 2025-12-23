from sqlmodel import SQLModel, Field, Relationship, Column, Index, UniqueConstraint, String, Text
from typing import Optional, List, TYPE_CHECKING
from datetime import datetime

if TYPE_CHECKING:
    from .conversation import Conversation

class Candidate(SQLModel, table=True):
    __tablename__ = "candidates"
    __table_args__ = (
        Index("idx_candidate_email", "email"),
        Index("idx_candidate_score", "score"),
        Index("idx_candidate_created_at", "created_at"),
        UniqueConstraint("email", name="uq_candidate_email"),
    )
    
    id: Optional[int] = Field(default=None, primary_key=True)
    name: str = Field(sa_column=Column(String(255), nullable=False, index=True))
    email: str = Field(sa_column=Column(String(255), nullable=False, unique=True))
    phone: Optional[str] = Field(default=None, sa_column=Column(String(50)))
    resume_text: str = Field(default="", sa_column=Column(Text))
    resume_path: Optional[str] = Field(default=None, sa_column=Column(String(500)))
    parsed_data: Optional[str] = Field(default=None, sa_column=Column(Text))
    skills: Optional[str] = Field(default=None, sa_column=Column(Text))
    experience_years: Optional[float] = Field(default=None)
    education: Optional[str] = Field(default=None, sa_column=Column(Text))
    score: Optional[float] = Field(default=None)
    tags: Optional[str] = Field(default=None, sa_column=Column(Text))
    embedding: Optional[str] = Field(default=None, sa_column=Column(Text))
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    
    conversations: List["Conversation"] = Relationship(back_populates="candidate")