"""
Application-wide constants and configuration values.
"""
from pathlib import Path

# File paths
DATA_DIR = Path("./data")
RESUME_DIR = DATA_DIR / "resumes"
UPLOAD_DIR = DATA_DIR / "uploads"

# File constraints
MAX_UPLOAD_SIZE_MB = 10
MAX_UPLOAD_SIZE_BYTES = MAX_UPLOAD_SIZE_MB * 1024 * 1024
ALLOWED_EXTENSIONS = {".pdf", ".txt", ".docx"}

# AI/LLM settings
DEFAULT_MODEL = "gemini-2.5-flash"
MAX_RESUME_LENGTH = 50000  # characters
SCORE_MIN = 0.0
SCORE_MAX = 100.0

# Database
DEFAULT_PAGE_SIZE = 50
MAX_PAGE_SIZE = 1000

# API
API_V1_PREFIX = "/api/v1"
API_TIMEOUT_SECONDS = 60

# Logging
LOG_FORMAT = (
    "%(asctime)s | %(levelname)s | %(name)s | "
    "%(filename)s:%(lineno)d | %(message)s"
)
