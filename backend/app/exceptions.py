"""
Custom exception classes for the application.
"""
from typing import Any, Optional


class AppException(Exception):
    """Base exception for all application errors."""
    
    def __init__(
        self,
        message: str,
        status_code: int = 500,
        details: Optional[dict[str, Any]] = None
    ):
        self.message = message
        self.status_code = status_code
        self.details = details or {}
        super().__init__(self.message)


class CandidateNotFoundError(AppException):
    """Raised when a candidate cannot be found."""
    
    def __init__(self, candidate_id: int):
        super().__init__(
            message=f"Candidate with ID {candidate_id} not found",
            status_code=404,
            details={"candidate_id": candidate_id}
        )


class InvalidFileError(AppException):
    """Raised when an uploaded file is invalid."""
    
    def __init__(self, reason: str, filename: Optional[str] = None):
        details = {"reason": reason}
        if filename:
            details["filename"] = filename
        
        super().__init__(
            message=f"Invalid file: {reason}",
            status_code=400,
            details=details
        )


class LLMError(AppException):
    """Raised when LLM operations fail."""
    
    def __init__(self, operation: str, original_error: Optional[Exception] = None):
        details = {"operation": operation}
        if original_error:
            details["original_error"] = str(original_error)
        
        super().__init__(
            message=f"LLM operation '{operation}' failed",
            status_code=500,
            details=details
        )


class ResumeProcessingError(AppException):
    """Raised when resume processing fails."""
    
    def __init__(self, reason: str, file_path: Optional[str] = None):
        details = {"reason": reason}
        if file_path:
            details["file_path"] = file_path
        
        super().__init__(
            message=f"Resume processing failed: {reason}",
            status_code=400,
            details=details
        )


class DatabaseError(AppException):
    """Raised when database operations fail."""
    
    def __init__(self, operation: str, original_error: Optional[Exception] = None):
        details = {"operation": operation}
        if original_error:
            details["original_error"] = str(original_error)
        
        super().__init__(
            message=f"Database operation '{operation}' failed",
            status_code=500,
            details=details
        )
