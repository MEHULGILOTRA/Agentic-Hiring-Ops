"""
Gmail integration routes for syncing and processing emails.
"""
from fastapi import APIRouter, BackgroundTasks, HTTPException, status
from pydantic import BaseModel
from typing import Optional
from datetime import datetime

from app.services.gmail_worker import GmailBackgroundWorker
from app.core.logger import setup_logger

router = APIRouter(prefix="/gmail", tags=["gmail"])
logger = setup_logger(__name__)


class GmailSyncRequest(BaseModel):
    """Request schema for Gmail sync."""
    query: str = ""
    max_results: Optional[int] = 100


class GmailSyncResponse(BaseModel):
    """Response schema for Gmail sync."""
    status: str
    query: str
    max_results: int
    timestamp: datetime
    message: str


@router.post(
    "/sync",
    response_model=GmailSyncResponse,
    summary="Sync Gmail inbox",
    description="Trigger background sync of Gmail inbox to process resume emails. "
                "Uses Gmail API with OAuth2 authentication."
)
async def sync_gmail(
    background_tasks: BackgroundTasks,
    request: GmailSyncRequest = GmailSyncRequest()
):
    """
    Trigger Gmail sync in the background.
    
    This endpoint starts a background task to:
    1. Connect to Gmail using OAuth2
    2. Search for emails matching the query
    3. Extract and process resume attachments
    4. Create candidate records
    
    Args:
        background_tasks: FastAPI background tasks manager
        request: Sync configuration (query, max_results)
    
    Returns:
        Sync initiation status
    
    Raises:
        HTTPException: If worker initialization fails
    
    Example:
        POST /gmail/sync
        {
            "query": "has:attachment subject:resume",
            "max_results": 50
        }
    """
    logger.info(
        "Gmail sync requested",
        extra={
            "query": request.query,
            "max_results": request.max_results
        }
    )
    
    try:
        worker = GmailBackgroundWorker()
    except Exception as e:
        logger.error(f"Failed to initialize Gmail worker: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to initialize Gmail sync worker"
        )
    
    # Schedule background task
    background_tasks.add_task(
        worker.sync_inbox,
        query=request.query,
        max_results=request.max_results
    )
    
    logger.info("Gmail sync task scheduled")
    
    return GmailSyncResponse(
        status="started",
        query=request.query or "all emails",
        max_results=request.max_results or 100,
        timestamp=datetime.utcnow(),
        message="Gmail sync started in background. Check logs for progress."
    )


@router.get(
    "/status",
    summary="Check Gmail sync status",
    description="Get the status of Gmail integration and authentication"
)
async def gmail_status():
    """
    Check Gmail integration status.
    
    Returns:
        Status information about Gmail configuration
    """
    from app.config import cfg
    from pathlib import Path
    
    credentials_exist = Path(cfg.google_oauth_client_path).exists()
    token_exist = Path(cfg.google_oauth_token_path).exists()
    
    status_info = {
        "configured": credentials_exist,
        "authenticated": token_exist,
        "credentials_path": cfg.google_oauth_client_path,
        "token_path": cfg.google_oauth_token_path,
        "timestamp": datetime.utcnow().isoformat()
    }
    
    if not credentials_exist:
        status_info["message"] = "Gmail OAuth credentials not found. Please add credentials.json"
    elif not token_exist:
        status_info["message"] = "Gmail not authenticated. Run authentication flow first."
    else:
        status_info["message"] = "Gmail integration ready"
    
    return status_info
