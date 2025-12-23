"""
Main FastAPI application entry point.
"""
from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
from datetime import datetime

from app.config import cfg
from app.db import init_db, close_db
from app.api.v1.hires import router as hires_router
from app.routes.gmail_routes import router as gmail_router
from app.api.v1.debug_llm import router as debug_llm_router
from app.schemas import HealthResponse, ErrorResponse
from app.exceptions import AppException
from app.core.logger import setup_logger

logger = setup_logger(__name__)


# -----------------------------
# Lifespan Context Manager
# -----------------------------

@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Manage application lifecycle events.
    
    Handles:
    - Database initialization on startup
    - Resource cleanup on shutdown
    """
    # Startup
    logger.info("Application starting up...")
    
    try:
        await init_db()
        logger.info("Database initialized successfully")
    except Exception as e:
        logger.error(f"Failed to initialize database: {e}")
        raise
    
    yield
    
    # Shutdown
    logger.info("Application shutting down...")
    
    try:
        await close_db()
        logger.info("Database connections closed successfully")
    except Exception as e:
        logger.error(f"Error during shutdown: {e}")


# -----------------------------
# Application Instance
# -----------------------------

app = FastAPI(
    title="Agentic Hiring Ops",
    description="AI-powered hiring operations system with resume processing and candidate matching",
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
)

# -----------------------------
# Middleware
# -----------------------------

# CORS Configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=[cfg.frontend_url, "http://localhost:8501"],  # Streamlit default
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Request Logging Middleware
@app.middleware("http")
async def log_requests(request: Request, call_next):
    """Log all incoming requests."""
    start_time = datetime.utcnow()
    
    logger.info(
        f"Request started: {request.method} {request.url.path}",
        extra={
            "method": request.method,
            "path": request.url.path,
            "client": request.client.host if request.client else None
        }
    )
    
    response = await call_next(request)
    
    duration = (datetime.utcnow() - start_time).total_seconds()
    
    logger.info(
        f"Request completed: {request.method} {request.url.path} - {response.status_code}",
        extra={
            "method": request.method,
            "path": request.url.path,
            "status_code": response.status_code,
            "duration_seconds": duration
        }
    )
    
    return response


# -----------------------------
# Exception Handlers
# -----------------------------

@app.exception_handler(AppException)
async def app_exception_handler(request: Request, exc: AppException):
    """Handle custom application exceptions."""
    logger.error(
        f"Application error: {exc.message}",
        extra={
            "status_code": exc.status_code,
            "details": exc.details,
            "path": request.url.path
        }
    )
    
    return JSONResponse(
        status_code=exc.status_code,
        content=ErrorResponse(
            error=exc.message,
            details=exc.details,
            timestamp=datetime.utcnow()
        ).model_dump()
    )


@app.exception_handler(Exception)
async def general_exception_handler(request: Request, exc: Exception):
    """Handle unexpected exceptions."""
    logger.exception(
        f"Unhandled exception: {str(exc)}",
        extra={"path": request.url.path}
    )
    
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content=ErrorResponse(
            error="Internal server error",
            details={"message": str(exc)},
            timestamp=datetime.utcnow()
        ).model_dump()
    )


# -----------------------------
# Route Inclusions
# -----------------------------

app.include_router(hires_router)
app.include_router(gmail_router)
app.include_router(debug_llm_router)


# -----------------------------
# Health Check Endpoint
# -----------------------------

@app.get(
    "/health",
    response_model=HealthResponse,
    tags=["system"],
    summary="Health check",
    description="Check if the API is running and healthy"
)
async def health():
    """
    Health check endpoint.
    
    Returns:
        Health status information
    """
    return HealthResponse(
        status="ok",
        timestamp=datetime.utcnow(),
        version="1.0.0"
    )


@app.get(
    "/",
    tags=["system"],
    summary="Root endpoint",
    description="API root with basic information"
)
async def root():
    """
    Root endpoint providing API information.
    
    Returns:
        Welcome message and API info
    """
    return {
        "message": "Agentic Hiring Ops API",
        "version": "1.0.0",
        "docs": "/docs",
        "health": "/health",
        "status": "running"
    }
