from sqlmodel import SQLModel, Field, Relationship, Column, Index, UniqueConstraint, String, Text
from typing import Optional, List
from datetime import datetime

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