from sqlmodel import SQLModel, Field, Column, Index, Text
from typing import Optional
from datetime import datetime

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