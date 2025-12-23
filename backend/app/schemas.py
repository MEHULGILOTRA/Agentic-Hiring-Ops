from pydantic import BaseModel, Field, EmailStr, field_validator
from typing import Optional, List, Dict, Any
from datetime import datetime
from app.constants import SCORE_MIN, SCORE_MAX


class ClientCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    email: EmailStr
    company: Optional[str] = Field(None, max_length=255)
    phone: Optional[str] = Field(None, max_length=50)
    industry: Optional[str] = Field(None, max_length=255)
    notes: Optional[str] = None
    
    @field_validator("name")
    @classmethod
    def validate_name(cls, v: str) -> str:
        if not v or not v.strip():
            raise ValueError("Name cannot be empty")
        return v.strip()


class ClientRead(BaseModel):
    id: int
    name: str
    email: str
    company: Optional[str]
    phone: Optional[str]
    industry: Optional[str]
    created_at: datetime
    
    class Config:
        from_attributes = True


class ClientDetail(ClientRead):
    notes: Optional[str]
    updated_at: datetime
    
    class Config:
        from_attributes = True


class JobDescriptionCreate(BaseModel):
    client_id: Optional[int] = None
    title: str = Field(..., min_length=1, max_length=500)
    description: str = Field(..., min_length=10)
    requirements: Optional[str] = None
    keywords: Optional[str] = None
    
    @field_validator("title", "description")
    @classmethod
    def validate_not_empty(cls, v: str) -> str:
        if not v or not v.strip():
            raise ValueError("Field cannot be empty")
        return v.strip()


class JobDescriptionRead(BaseModel):
    id: int
    client_id: Optional[int]
    title: str
    description: str
    status: str
    created_at: datetime
    
    class Config:
        from_attributes = True


class CandidateCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    email: EmailStr
    phone: Optional[str] = Field(None, max_length=50)
    resume_text: Optional[str] = Field(default="")
    skills: Optional[str] = None
    experience_years: Optional[float] = None
    education: Optional[str] = None
    
    @field_validator("name")
    @classmethod
    def validate_name(cls, v: str) -> str:
        if not v or not v.strip():
            raise ValueError("Name cannot be empty")
        return v.strip()


class CandidateRead(BaseModel):
    id: int
    name: str
    email: str
    phone: Optional[str]
    score: Optional[float]
    experience_years: Optional[float]
    created_at: datetime
    
    class Config:
        from_attributes = True


class CandidateDetail(CandidateRead):
    resume_text: str
    resume_path: Optional[str]
    skills: Optional[str]
    education: Optional[str]
    tags: Optional[str]
    parsed_data: Optional[str]
    updated_at: datetime
    
    class Config:
        from_attributes = True


class CandidateWithParsedData(BaseModel):
    id: int
    name: str
    email: str
    phone: Optional[str]
    skills: List[str] = []
    experience_years: Optional[float]
    education: Optional[str]
    score: Optional[float]
    
    class Config:
        from_attributes = True


class ChatMessage(BaseModel):
    message: str = Field(..., min_length=1, max_length=5000)
    candidate_id: Optional[int] = None
    session_id: Optional[str] = None
    
    @field_validator("message")
    @classmethod
    def validate_message(cls, v: str) -> str:
        if not v or not v.strip():
            raise ValueError("Message cannot be empty")
        return v.strip()


class ChatResponse(BaseModel):
    agent_response: str
    candidate_id: Optional[int] = None
    conversation_id: Optional[int] = None
    session_id: Optional[str] = None


class ConversationHistory(BaseModel):
    role: str
    content: str
    timestamp: datetime


class CandidateScore(BaseModel):
    score: float = Field(..., ge=SCORE_MIN, le=SCORE_MAX)
    
    @field_validator("score")
    @classmethod
    def validate_score(cls, v: float) -> float:
        if not (SCORE_MIN <= v <= SCORE_MAX):
            raise ValueError(f"Score must be between {SCORE_MIN} and {SCORE_MAX}")
        return round(v, 2)


class CandidateMatch(BaseModel):
    id: int
    name: str
    email: str
    score: float
    reasons: List[str]
    skills: Optional[str] = None
    experience_years: Optional[float] = None
    match_percentage: float


class SearchResult(BaseModel):
    candidate: CandidateRead
    relevance_score: float
    matching_keywords: List[str]
    reasons: List[str]


class SearchRequest(BaseModel):
    query: str = Field(..., min_length=3, max_length=1000)
    keywords: Optional[List[str]] = None
    limit: int = Field(default=3, ge=1, le=10)
    
    @field_validator("query")
    @classmethod
    def validate_query(cls, v: str) -> str:
        if not v or not v.strip():
            raise ValueError("Query cannot be empty")
        return v.strip()


class SearchResponse(BaseModel):
    query: str
    total_results: int
    top_candidates: List[SearchResult]
    search_time_ms: float


class MatchResponse(BaseModel):
    best_candidate: CandidateMatch
    all_candidates: List[CandidateMatch]
    total_evaluated: int


class UploadResponse(BaseModel):
    path: str
    extracted_text: str
    filename: str
    size_bytes: int
    parsed_data: Optional[Dict[str, Any]] = None


class ResumeParseResult(BaseModel):
    name: Optional[str]
    email: Optional[str]
    phone: Optional[str]
    skills: List[str]
    experience_years: Optional[float]
    education: Optional[str]
    summary: Optional[str]


class HealthResponse(BaseModel):
    status: str
    timestamp: datetime
    version: str = "1.0.0"
    database_connected: bool = True


class ErrorResponse(BaseModel):
    error: str
    details: Optional[Dict[str, Any]] = None
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    path: Optional[str] = None


class BulkCandidateUpload(BaseModel):
    candidates: List[CandidateCreate]
    
    @field_validator("candidates")
    @classmethod
    def validate_candidates_list(cls, v: List[CandidateCreate]) -> List[CandidateCreate]:
        if not v:
            raise ValueError("Candidates list cannot be empty")
        if len(v) > 100:
            raise ValueError("Cannot upload more than 100 candidates at once")
        return v
