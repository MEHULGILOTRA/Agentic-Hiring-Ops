from sqlmodel import SQLModel, Field, Relationship, Column, Index, UniqueConstraint
from typing import Optional, TYPE_CHECKING, List
from datetime import datetime
from sqlalchemy import String, Text, JSON
from sqlalchemy.types import TypeDecorator
import json as json_lib

if TYPE_CHECKING:
    pass


class JSONType(TypeDecorator):
    impl = Text
    cache_ok = True

    def process_bind_param(self, value, dialect):
        if value is not None:
            return json_lib.dumps(value)
        return value

    def process_result_value(self, value, dialect):
        if value is not None:
            return json_lib.loads(value)
        return value


class Client(SQLModel, table=True):
    __tablename__ = "clients"
    __table_args__ = (
        Index("idx_client_name", "name"),
        Index("idx_client_email", "email"),
        UniqueConstraint("email", name="uq_client_email"),
    )
    
    id: Optional[int] = Field(default=None, primary_key=True)
    name: str = Field(sa_column=Column(String(255), nullable=False, index=True))
    email: str = Field(sa_column=Column(String(255), nullable=False, unique=True))
    company: Optional[str] = Field(default=None, sa_column=Column(String(255)))
    phone: Optional[str] = Field(default=None, sa_column=Column(String(50)))
    industry: Optional[str] = Field(default=None, sa_column=Column(String(255)))
    notes: Optional[str] = Field(default=None, sa_column=Column(Text))
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    
    job_descriptions: List["JobDescription"] = Relationship(back_populates="client")
    
    def __repr__(self) -> str:
        return f"Client(id={self.id}, name={self.name}, company={self.company})"
    
    class Config:
        arbitrary_types_allowed = True


class JobDescription(SQLModel, table=True):
    __tablename__ = "job_descriptions"
    __table_args__ = (
        Index("idx_jd_client_id", "client_id"),
        Index("idx_jd_title", "title"),
        Index("idx_jd_created_at", "created_at"),
    )
    
    id: Optional[int] = Field(default=None, primary_key=True)
    client_id: Optional[int] = Field(default=None, foreign_key="clients.id")
    title: str = Field(sa_column=Column(String(500), nullable=False))
    description: str = Field(sa_column=Column(Text, nullable=False))
    requirements: Optional[str] = Field(default=None, sa_column=Column(Text))
    keywords: Optional[str] = Field(default=None, sa_column=Column(Text))
    status: str = Field(default="open", sa_column=Column(String(50)))
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    
    client: Optional[Client] = Relationship(back_populates="job_descriptions")
    
    def __repr__(self) -> str:
        return f"JobDescription(id={self.id}, title={self.title})"
    
    class Config:
        arbitrary_types_allowed = True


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
    parsed_data: Optional[str] = Field(default=None, sa_column=Column(Text, nullable=True))
    skills: Optional[str] = Field(default=None, sa_column=Column(Text))
    experience_years: Optional[float] = Field(default=None)
    education: Optional[str] = Field(default=None, sa_column=Column(Text))
    score: Optional[float] = Field(default=None)
    tags: Optional[str] = Field(default=None, sa_column=Column(Text))
    embedding: Optional[str] = Field(default=None, sa_column=Column(Text))
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    
    conversations: List["Conversation"] = Relationship(back_populates="candidate")
    
    def __repr__(self) -> str:
        return f"Candidate(id={self.id}, name={self.name}, email={self.email})"
    
    class Config:
        arbitrary_types_allowed = True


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
    
    candidate: Optional[Candidate] = Relationship(back_populates="conversations")
    
    def __repr__(self) -> str:
        return f"Conversation(id={self.id}, session={self.session_id})"
    
    class Config:
        arbitrary_types_allowed = True


class SearchQuery(SQLModel, table=True):
    __tablename__ = "search_queries"
    __table_args__ = (
        Index("idx_search_query_created_at", "created_at"),
    )
    
    id: Optional[int] = Field(default=None, primary_key=True)
    query_text: str = Field(sa_column=Column(Text, nullable=False))
    keywords: Optional[str] = Field(default=None, sa_column=Column(Text))
    results_count: int = Field(default=0)
    top_candidate_id: Optional[int] = Field(default=None)
    created_at: datetime = Field(default_factory=datetime.utcnow)
    
    def __repr__(self) -> str:
        return f"SearchQuery(id={self.id}, results={self.results_count})"
    
    class Config:
        arbitrary_types_allowed = True
