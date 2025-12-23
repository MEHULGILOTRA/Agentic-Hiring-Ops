"""
Debug endpoints for testing LLM functionality.
"""
from fastapi import APIRouter, HTTPException, status
from fastapi.responses import StreamingResponse
import asyncio
import json
from datetime import datetime

from app.gcloud.gemini_wrapper import GeminiLLM
from app.config import cfg
from app.core.logger import setup_logger
from app.exceptions import LLMError

router = APIRouter(prefix="/debug", tags=["debug"])
logger = setup_logger(__name__)


@router.get(
    "/llm",
    summary="Test LLM connectivity",
    description="Simple test to verify LLM configuration and connectivity"
)
async def test_llm():
    """
    Test LLM with a simple prompt (non-streaming).
    
    Returns:
        Test result with status, model info, and response
    
    Raises:
        HTTPException: If LLM test fails
    """
    logger.info("LLM debug test started")
    
    try:
        llm = GeminiLLM(
            model=cfg.routing_model,
            api_key=cfg.google_api_key
        )
        
        test_prompt = "Say OK in one word."
        response = await llm.ainvoke(test_prompt)
        
        logger.info("LLM debug test succeeded", extra={"response": response})
        
        return {
            "status": "success",
            "model": cfg.routing_model,
            "response": response,
            "timestamp": datetime.utcnow().isoformat(),
            "test_prompt": test_prompt
        }
        
    except LLMError as e:
        logger.error(f"LLM debug test failed: {e}")
        
        return {
            "status": "error",
            "model": cfg.routing_model,
            "error": str(e),
            "details": e.details if hasattr(e, 'details') else {},
            "timestamp": datetime.utcnow().isoformat()
        }
    except Exception as e:
        logger.exception("Unexpected error in LLM debug test")
        
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={
                "status": "error",
                "error": "Unexpected error during LLM test",
                "message": str(e)
            }
        )


@router.get(
    "/llm/stream",
    summary="Test LLM streaming",
    description="Test LLM streaming capability with Server-Sent Events (SSE)"
)
async def test_llm_stream():
    """
    Test LLM streaming with SSE.
    
    Returns:
        StreamingResponse with chunked LLM output
    
    Raises:
        HTTPException: If streaming initialization fails
    """
    logger.info("LLM streaming test started")
    
    try:
        llm = GeminiLLM(
            model=cfg.routing_model,
            api_key=cfg.google_api_key
        )
    except Exception as e:
        logger.error(f"Failed to initialize LLM for streaming: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to initialize LLM"
        )
    
    queue: asyncio.Queue = asyncio.Queue()
    test_prompt = "Count from 1 to 5, one number at a time."
    streaming_complete = asyncio.Event()
    
    async def send_chunk(chunk: str):
        """
        Callback to send chunks to the queue.
        
        Args:
            chunk: Text chunk from LLM
        """
        await queue.put(json.dumps({"chunk": chunk}))
    
    async def stream_producer():
        """
        Background task to produce stream chunks.
        """
        try:
            await llm.astream(test_prompt, send_chunk)
            logger.info("LLM streaming completed successfully")
        except Exception as e:
            logger.error(f"Streaming error: {e}")
            await queue.put(json.dumps({"error": str(e)}))
        finally:
            # Signal completion
            await queue.put(None)
            streaming_complete.set()
    
    async def event_generator():
        """
        Generate Server-Sent Events from the queue.
        
        Yields:
            Formatted SSE data
        """
        # Start the streaming task
        asyncio.create_task(stream_producer())
        
        chunk_count = 0
        
        while True:
            # Get next chunk from queue
            try:
                chunk = await asyncio.wait_for(queue.get(), timeout=30.0)
            except asyncio.TimeoutError:
                logger.warning("Streaming timeout reached")
                yield f"data: {json.dumps({'error': 'timeout'})}\n\n"
                break
            
            # Check for completion
            if chunk is None:
                logger.info(
                    f"Streaming completed. Total chunks: {chunk_count}"
                )
                yield f"data: {json.dumps({'done': True, 'total_chunks': chunk_count})}\n\n"
                break
            
            # Send chunk
            chunk_count += 1
            yield f"data: {chunk}\n\n"
    
    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no"  # Disable nginx buffering
        }
    )


@router.get(
    "/config",
    summary="Show current configuration",
    description="Display current LLM and system configuration (sensitive data hidden)"
)
async def show_config():
    """
    Display current configuration for debugging.
    
    Returns:
        Configuration information (with sensitive data masked)
    """
    return {
        "model": cfg.routing_model,
        "api_key_configured": bool(cfg.google_api_key),
        "api_key_length": len(cfg.google_api_key) if cfg.google_api_key else 0,
        "database_type": cfg.database_url.split(":")[0] if cfg.database_url else None,
        "server": {
            "host": cfg.server_host,
            "port": cfg.server_port
        },
        "log_level": cfg.log_level,
        "timestamp": datetime.utcnow().isoformat()
    }
