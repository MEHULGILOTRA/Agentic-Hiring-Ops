"""
Utilities for loading and processing resume files.
"""
from pathlib import Path
from typing import Optional, List, Dict
from app.models import Candidate
from app.constants import RESUME_DIR
from app.core.logger import setup_logger
from app.exceptions import ResumeProcessingError

logger = setup_logger(__name__)


def get_resume_text(candidate: Candidate) -> Optional[str]:
    """
    Get resume text from candidate object or file.
    
    Tries to get resume text in the following order:
    1. From candidate.resume_text field
    2. From candidate.resume_path file
    
    Args:
        candidate: Candidate model instance
    
    Returns:
        Resume text if available, None otherwise
    """
    # First, try the resume_text field
    if candidate.resume_text and candidate.resume_text.strip():
        logger.debug(
            "Resume loaded from database field",
            extra={"candidate_id": candidate.id}
        )
        return candidate.resume_text
    
    # Fall back to reading from file
    if candidate.resume_path:
        try:
            resume_path = Path(candidate.resume_path)
            
            if not resume_path.exists():
                logger.warning(
                    f"Resume file not found: {resume_path}",
                    extra={"candidate_id": candidate.id}
                )
                return None
            
            text = resume_path.read_text(encoding="utf-8")
            logger.debug(
                "Resume loaded from file",
                extra={"candidate_id": candidate.id, "path": str(resume_path)}
            )
            return text
            
        except Exception as e:
            logger.error(
                f"Failed to read resume file: {e}",
                extra={"candidate_id": candidate.id, "path": candidate.resume_path}
            )
            return None
    
    logger.debug(
        "No resume available for candidate",
        extra={"candidate_id": candidate.id}
    )
    return None


def load_all_resumes() -> List[Dict[str, str]]:
    """
    Load all resume files from the resume directory.
    
    Scans the resume directory for .txt files and loads their content.
    Skips files that cannot be read or are empty.
    
    Returns:
        List of dictionaries containing:
            - candidate_name: Extracted from filename
            - resume_text: File content
            - file_path: Full path to file
    
    Raises:
        ResumeProcessingError: If the resume directory doesn't exist
    """
    if not RESUME_DIR.exists():
        logger.warning(f"Resume directory does not exist: {RESUME_DIR}")
        return []
    
    resumes: List[Dict[str, str]] = []
    processed_count = 0
    error_count = 0
    
    for file_path in RESUME_DIR.glob("*.txt"):
        try:
            # Read file content
            text = file_path.read_text(encoding="utf-8").strip()
            
            # Skip empty files
            if not text:
                logger.debug(f"Skipping empty resume file: {file_path.name}")
                continue
            
            # Extract candidate name from filename
            # Format: candidate_123.txt or FirstName_LastName.txt
            candidate_name = file_path.stem
            candidate_name = candidate_name.replace("candidate_", "")
            candidate_name = candidate_name.replace("_", " ").title()
            
            resumes.append({
                "candidate_name": candidate_name,
                "resume_text": text,
                "file_path": str(file_path),
            })
            
            processed_count += 1
            
        except UnicodeDecodeError as e:
            error_count += 1
            logger.warning(
                f"Failed to decode resume file (invalid encoding): {file_path.name}",
                extra={"error": str(e)}
            )
        except Exception as e:
            error_count += 1
            logger.warning(
                f"Failed to process resume file: {file_path.name}",
                extra={"error": str(e)}
            )
    
    logger.info(
        f"Loaded {processed_count} resumes from {RESUME_DIR}",
        extra={"processed": processed_count, "errors": error_count}
    )
    
    return resumes


def save_resume_file(
    candidate_name: str,
    content: str,
    file_extension: str = ".txt"
) -> Path:
    """
    Save resume content to a file.
    
    Args:
        candidate_name: Name of the candidate
        content: Resume text content
        file_extension: File extension (default: .txt)
    
    Returns:
        Path to the saved file
    
    Raises:
        ResumeProcessingError: If file saving fails
    """
    try:
        # Ensure resume directory exists
        RESUME_DIR.mkdir(parents=True, exist_ok=True)
        
        # Sanitize filename
        safe_name = candidate_name.replace(" ", "_")
        safe_name = "".join(c for c in safe_name if c.isalnum() or c == "_")
        
        file_path = RESUME_DIR / f"{safe_name}{file_extension}"
        
        # Write content
        file_path.write_text(content, encoding="utf-8")
        
        logger.info(
            f"Resume saved: {file_path.name}",
            extra={"candidate": candidate_name, "size": len(content)}
        )
        
        return file_path
        
    except Exception as e:
        logger.error(f"Failed to save resume file: {e}")
        raise ResumeProcessingError(f"Failed to save resume: {e}")


def delete_resume_file(file_path: str) -> bool:
    """
    Delete a resume file from the filesystem.
    
    Args:
        file_path: Path to the resume file
    
    Returns:
        True if file was deleted, False if file didn't exist
    
    Raises:
        ResumeProcessingError: If deletion fails
    """
    try:
        path = Path(file_path)
        
        if not path.exists():
            logger.debug(f"Resume file not found for deletion: {file_path}")
            return False
        
        path.unlink()
        logger.info(f"Resume file deleted: {file_path}")
        return True
        
    except Exception as e:
        logger.error(f"Failed to delete resume file: {e}")
        raise ResumeProcessingError(f"Failed to delete resume: {e}", file_path)
