from fastapi import (
    APIRouter,
    Depends,
    BackgroundTasks,
    UploadFile,
    File,
    Form,
    HTTPException,
    WebSocket,
    WebSocketDisconnect,
    status,
    Query
)
from sqlmodel.ext.asyncio.session import AsyncSession
from pathlib import Path
from datetime import datetime
from typing import Optional, List
import PyPDF2

from app.db import get_session, AsyncSessionLocal
from app.schemas import (
    CandidateCreate, CandidateRead, CandidateDetail,
    ChatMessage, ChatResponse,
    SearchRequest, SearchResponse,
    MatchResponse, UploadResponse,
    ClientCreate, ClientRead, ClientDetail,
    JobDescriptionCreate, JobDescriptionRead
)
from app.services.agent_manager import AgentManager
from app.services.candidate_service import CandidateService
from app.services.search_service import SearchService
from app.services.conversation_service import ConversationService
from app.services.client_service import ClientService
from app.core.logger import setup_logger
from app.models import Candidate
from app.constants import (
    MAX_UPLOAD_SIZE_BYTES,
    ALLOWED_EXTENSIONS,
    RESUME_DIR
)
from app.exceptions import (
    CandidateNotFoundError,
    AppException
)

router = APIRouter(prefix="/api/v1/hires", tags=["hires"])
logger = setup_logger(__name__)


async def get_agent_manager() -> AgentManager:
    return AgentManager()


@router.post(
    "/clients",
    response_model=ClientRead,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new client"
)
async def create_client(
    payload: ClientCreate,
    session: AsyncSession = Depends(get_session)
):
    try:
        service = ClientService(session)
        client = await service.create_client(payload)
        return client
    except AppException as e:
        raise HTTPException(status_code=e.status_code, detail=e.message)
    except Exception as e:
        logger.exception("Client creation failed")
        raise HTTPException(status_code=500, detail=str(e))


@router.get(
    "/clients",
    response_model=List[ClientRead],
    summary="List all clients"
)
async def list_clients(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    session: AsyncSession = Depends(get_session)
):
    try:
        service = ClientService(session)
        clients = await service.list_clients(skip, limit)
        return clients
    except Exception as e:
        logger.exception("Failed to list clients")
        raise HTTPException(status_code=500, detail=str(e))


@router.get(
    "/clients/{client_id}",
    response_model=ClientDetail,
    summary="Get client details"
)
async def get_client(
    client_id: int,
    session: AsyncSession = Depends(get_session)
):
    try:
        service = ClientService(session)
        client = await service.get_client(client_id)
        
        if not client:
            raise HTTPException(status_code=404, detail="Client not found")
        
        return client
    except HTTPException:
        raise
    except Exception as e:
        logger.exception("Failed to get client")
        raise HTTPException(status_code=500, detail=str(e))


@router.post(
    "/job-descriptions",
    response_model=JobDescriptionRead,
    status_code=status.HTTP_201_CREATED,
    summary="Create a job description"
)
async def create_job_description(
    payload: JobDescriptionCreate,
    session: AsyncSession = Depends(get_session)
):
    try:
        service = ClientService(session)
        jd = await service.create_job_description(payload)
        return jd
    except AppException as e:
        raise HTTPException(status_code=e.status_code, detail=e.message)
    except Exception as e:
        logger.exception("Job description creation failed")
        raise HTTPException(status_code=500, detail=str(e))


@router.post(
    "/candidates",
    response_model=CandidateRead,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new candidate with automatic resume parsing"
)
async def create_candidate(
    payload: CandidateCreate,
    background_tasks: BackgroundTasks,
    session: AsyncSession = Depends(get_session),
    agent_manager: AgentManager = Depends(get_agent_manager),
):
    logger.info(f"Creating candidate: {payload.name}")
    
    service = CandidateService(session, agent_manager)
    
    try:
        candidate = await service.create_candidate(payload, auto_parse=True)
    except AppException as e:
        raise HTTPException(status_code=e.status_code, detail=e.message)
    except Exception as e:
        logger.exception("Candidate creation failed")
        raise HTTPException(status_code=400, detail=str(e))
    
    async def score_and_update(candidate_id: int, resume_text: str):
        logger.info("Background scoring started", extra={"candidate_id": candidate_id})
        
        try:
            async with AsyncSessionLocal() as bg_session:
                score = await agent_manager.score_resume(resume_text)
                
                candidate_db = await bg_session.get(Candidate, candidate_id)
                if candidate_db:
                    candidate_db.score = score
                    candidate_db.updated_at = datetime.utcnow()
                    bg_session.add(candidate_db)
                    await bg_session.commit()
                
                logger.info(
                    f"Background scoring completed: {score}",
                    extra={"candidate_id": candidate_id}
                )
        except Exception as e:
            logger.error(
                f"Background scoring failed: {e}",
                extra={"candidate_id": candidate_id}
            )
    
    if candidate.resume_text:
        background_tasks.add_task(score_and_update, candidate.id, candidate.resume_text)
    
    return candidate


@router.get(
    "/candidates",
    response_model=List[CandidateRead],
    summary="List candidates with optional filters"
)
async def list_candidates(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    min_score: Optional[float] = Query(None, ge=0, le=100),
    has_resume: Optional[bool] = Query(None),
    session: AsyncSession = Depends(get_session),
    agent_manager: AgentManager = Depends(get_agent_manager)
):
    try:
        service = CandidateService(session, agent_manager)
        candidates = await service.list_candidates(skip, limit, min_score, has_resume)
        return candidates
    except Exception as e:
        logger.exception("Failed to list candidates")
        raise HTTPException(status_code=500, detail=str(e))


@router.get(
    "/candidates/{candidate_id}",
    response_model=CandidateDetail,
    summary="Get candidate details"
)
async def get_candidate(
    candidate_id: int,
    session: AsyncSession = Depends(get_session),
    agent_manager: AgentManager = Depends(get_agent_manager)
):
    try:
        service = CandidateService(session, agent_manager)
        candidate = await service.get_candidate(candidate_id)
        return candidate
    except CandidateNotFoundError as e:
        raise HTTPException(status_code=404, detail=e.message)
    except Exception as e:
        logger.exception("Failed to get candidate")
        raise HTTPException(status_code=500, detail=str(e))


@router.post(
    "/upload",
    response_model=UploadResponse,
    summary="Upload and parse resume file"
)
async def upload_resume(
    file: UploadFile = File(...),
    candidate_name: str = Form(...)
):
    logger.info(
        f"Processing resume upload",
        extra={"candidate": candidate_name, "file_name": file.filename}
    )
    
    file_extension = Path(file.filename).suffix.lower()
    
    if file_extension not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid file type. Allowed: {', '.join(ALLOWED_EXTENSIONS)}"
        )
    
    try:
        content = await file.read()
        file_size = len(content)
        
        if file_size > MAX_UPLOAD_SIZE_BYTES:
            raise HTTPException(
                status_code=413,
                detail=f"File too large. Maximum: {MAX_UPLOAD_SIZE_BYTES / 1024 / 1024}MB"
            )
        
    except Exception as e:
        logger.error(f"Failed to read file: {e}")
        raise HTTPException(status_code=400, detail="Failed to read file")
    
    safe_name = candidate_name.replace(" ", "_")
    filename = f"{safe_name}{file_extension}"
    
    try:
        RESUME_DIR.mkdir(parents=True, exist_ok=True)
        full_path = RESUME_DIR / filename
        full_path.write_bytes(content)
    except Exception as e:
        logger.error(f"Failed to save file: {e}")
        raise HTTPException(status_code=500, detail="Failed to save file")
    
    extracted_text = ""
    if file_extension == ".pdf":
        try:
            import io
            pdf_reader = PyPDF2.PdfReader(io.BytesIO(content))
            
            for page in pdf_reader.pages:
                text = page.extract_text()
                if text:
                    extracted_text += text + "\n"
                    
        except Exception as e:
            logger.error(f"PDF extraction failed: {e}")
            extracted_text = "PDF text extraction failed"
    
    elif file_extension == ".txt":
        try:
            extracted_text = content.decode("utf-8")
        except Exception as e:
            logger.error(f"Text decoding failed: {e}")
            extracted_text = "Text decoding failed"
    
    txt_path = RESUME_DIR / f"{safe_name}.txt"
    try:
        txt_path.write_text(extracted_text, encoding="utf-8")
    except Exception as e:
        logger.warning(f"Failed to save extracted text: {e}")
    
    logger.info(
        "Resume upload completed",
        extra={
            "candidate": candidate_name,
            "file_size": file_size,
            "extracted_length": len(extracted_text)
        }
    )
    
    return UploadResponse(
        path=str(txt_path),
        extracted_text=extracted_text.strip(),
        filename=filename,
        size_bytes=file_size
    )


@router.post(
    "/search",
    response_model=SearchResponse,
    summary="Search candidates with RAG-based ranking"
)
async def search_candidates(
    request: SearchRequest,
    session: AsyncSession = Depends(get_session)
):
    logger.info(f"Searching candidates: {request.query}")
    
    try:
        service = SearchService(session)
        results, search_time = await service.search_candidates(
            request.query,
            request.keywords,
            request.limit
        )
        
        return SearchResponse(
            query=request.query,
            total_results=len(results),
            top_candidates=results,
            search_time_ms=search_time
        )
        
    except Exception as e:
        logger.exception("Search failed")
        raise HTTPException(status_code=500, detail=str(e))


@router.post(
    "/chat",
    response_model=ChatResponse,
    summary="Chat with AI about candidates (with memory)"
)
async def chat(
    msg: ChatMessage,
    session: AsyncSession = Depends(get_session),
    agent_manager: AgentManager = Depends(get_agent_manager),
):
    logger.info("Chat request received", extra={"message_preview": msg.message[:50]})
    
    try:
        candidate = None
        
        if msg.candidate_id:
            candidate_service = CandidateService(session, agent_manager)
            try:
                candidate = await candidate_service.get_candidate(msg.candidate_id)
            except CandidateNotFoundError:
                pass
        
        conversation_service = ConversationService(session)
        response = await conversation_service.chat(msg, candidate)
        
        return response
        
    except Exception as e:
        logger.exception("Chat failed")
        raise HTTPException(status_code=500, detail=str(e))


@router.post(
    "/match",
    response_model=MatchResponse,
    summary="Match candidates to job description (Top 3 with reasons)"
)
async def match_candidates(
    job_description: str,
    limit: int = Query(3, ge=1, le=10),
    session: AsyncSession = Depends(get_session)
):
    logger.info("Matching candidates to JD")
    
    try:
        service = SearchService(session)
        matches = await service.get_top_matches_for_jd(job_description, limit)
        
        if not matches:
            raise HTTPException(status_code=404, detail="No candidates found")
        
        best_match = matches[0]
        
        return MatchResponse(
            best_candidate=best_match,
            all_candidates=matches,
            total_evaluated=len(matches)
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.exception("Matching failed")
        raise HTTPException(status_code=500, detail=str(e))


@router.websocket("/ws/agent/{candidate_id}")
async def websocket_agent(ws: WebSocket, candidate_id: int):
    await ws.accept()
    logger.info("WebSocket connected", extra={"candidate_id": candidate_id})
    
    try:
        payload = await ws.receive_json()
        
        if payload.get("op") != "start":
            await ws.send_json({"error": "expected op=start"})
            return
        
        async with AsyncSessionLocal() as session:
            candidate = await session.get(Candidate, candidate_id)
            
            if not candidate:
                await ws.send_json({"error": f"Candidate {candidate_id} not found"})
                return
            
            agent_manager = AgentManager()
            
            async def send_chunk(token: str):
                await ws.send_json({"chunk": token})
            
            try:
                await agent_manager.stream_summary(
                    candidate.resume_text or "No resume available",
                    send_chunk
                )
                
                await ws.send_json({"done": True})
                
            except Exception as e:
                logger.error(f"Streaming failed: {e}")
                await ws.send_json({"error": "Streaming failed"})
    
    except WebSocketDisconnect:
        logger.info("WebSocket disconnected", extra={"candidate_id": candidate_id})
    except Exception as e:
        logger.error(f"WebSocket error: {e}", extra={"candidate_id": candidate_id})
        try:
            await ws.send_json({"error": str(e)})
        except:
            pass
    finally:
        try:
            await ws.close()
        except:
            pass
