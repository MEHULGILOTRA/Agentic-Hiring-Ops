"""
Application configuration using Pydantic settings.
"""
from pydantic import Field, field_validator
from pydantic_settings import BaseSettings
from pathlib import Path
from typing import Optional


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""
    
    # Google API
    google_api_key: str = Field(..., env="GOOGLE_API_KEY")
    google_oauth_client_path: str = Field("./credentials.json", env="GOOGLE_OAUTH_CLIENT_PATH")
    google_oauth_token_path: str = Field("./token.json", env="GOOGLE_OAUTH_TOKEN_PATH")
    
    # Database
    database_url: str = Field("sqlite+aiosqlite:///./data.db", env="DATABASE_URL")
    use_firestore: bool = Field(False, env="USE_FIRESTORE")
    
    # Server
    server_host: str = Field("0.0.0.0", env="SERVER_HOST")
    server_port: int = Field(8000, env="SERVER_PORT")
    frontend_url: str = Field("http://localhost:5173", env="FRONTEND_URL")
    
    # Redis
    redis_url: str = Field("redis://localhost:6379/0", env="REDIS_URL")
    
    # AI Model
    routing_model: str = Field("gemini-2.5-flash", env="ROUTING_MODEL")
    
    # Logging
    log_level: str = Field("INFO", env="LOG_LEVEL")
    
    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        case_sensitive = False
    
    @field_validator("google_api_key")
    @classmethod
    def validate_api_key(cls, v: str) -> str:
        """Ensure API key is not empty."""
        if not v or not v.strip():
            raise ValueError("GOOGLE_API_KEY cannot be empty")
        return v.strip()
    
    @field_validator("server_port")
    @classmethod
    def validate_port(cls, v: int) -> int:
        """Ensure port is within valid range."""
        if not (1 <= v <= 65535):
            raise ValueError("Server port must be between 1 and 65535")
        return v
    
    @field_validator("log_level")
    @classmethod
    def validate_log_level(cls, v: str) -> str:
        """Ensure log level is valid."""
        valid_levels = {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}
        v_upper = v.upper()
        if v_upper not in valid_levels:
            raise ValueError(f"Log level must be one of: {', '.join(valid_levels)}")
        return v_upper
    
    def ensure_directories(self) -> None:
        """Create necessary directories if they don't exist."""
        from app.constants import DATA_DIR, RESUME_DIR, UPLOAD_DIR
        
        for directory in [DATA_DIR, RESUME_DIR, UPLOAD_DIR]:
            directory.mkdir(parents=True, exist_ok=True)


cfg = Settings()
# Ensure directories exist on import
cfg.ensure_directories()
