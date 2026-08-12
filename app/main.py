import logging
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from starlette.exceptions import HTTPException as StarletteHTTPException

from .api import auth, customer, health, provider
from .core.config import settings
from .core.database import close_db, engine
from .core.dependencies import get_current_user
from .core.exceptions import (
    AppError,
    app_error_handler,
    general_exception_handler,
    http_exception_handler,
    validation_exception_handler,
)

# Configure logging
logging.basicConfig(
    level=logging.INFO if settings.APP_ENV == "production" else logging.DEBUG,
    format="[%(asctime)s] %(levelname)s - %(name)s - %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Lifespan context manager for startup and shutdown events."""
    # Startup
    logger.info(f"Starting {settings.APP_NAME} v0.1.0")
    logger.info(f"Environment: {settings.APP_ENV}")
    logger.info(f"Debug mode: {settings.DEBUG}")

    # Test database connection
    try:
        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
        logger.info("✓ Database connection established")
    except Exception as e:
        logger.error(f"✗ Database connection failed: {e}")
        raise

    yield

    # Shutdown
    logger.info("Shutting down application...")
    await close_db()
    logger.info("✓ Database connections closed")


# Create FastAPI app
app = FastAPI(
    title=settings.APP_NAME,
    version="0.1.0",
    description="TradeLink API - Service Marketplace Platform",
    docs_url="/docs" if settings.DEBUG else None,
    redoc_url="/redoc" if settings.DEBUG else None,
    openapi_url="/openapi.json" if settings.DEBUG else None,
    lifespan=lifespan,
)

# ── CORS Middleware ──────────────────────────────────────────────────
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Exception Handlers ──────────────────────────────────────────────
app.add_exception_handler(AppError, app_error_handler)
app.add_exception_handler(HTTPException, http_exception_handler)
app.add_exception_handler(StarletteHTTPException, http_exception_handler)
app.add_exception_handler(RequestValidationError, validation_exception_handler)
app.add_exception_handler(Exception, general_exception_handler)

# ── Include Routers ──────────────────────────────────────────────────
app.include_router(auth.router, prefix="/api/v1", tags=["Authentication"])
app.include_router(health.router, prefix="/api/v1/health", tags=["Health"])
app.include_router(customer.router, prefix="/api/v1", tags=["Customer"])
app.include_router(provider.router, prefix="/api/v1", tags=["Provider"])


# ── Root Endpoint ────────────────────────────────────────────────────
@app.get("/", tags=["Root"])
async def root():
    """Root endpoint with API information."""
    return {
        "name": settings.APP_NAME,
        "version": "0.1.0",
        "status": "running",
        "environment": settings.APP_ENV,
        "docs": "/docs" if settings.DEBUG else None,
        "health": "/api/v1/health",
        "auth": "/api/v1/auth",
    }


# ── Health Check (legacy path) ──────────────────────────────────────
@app.get("/health", tags=["Root"])
async def health_check_legacy():
    """Legacy health check endpoint."""
    return {"status": "healthy", "service": settings.APP_NAME}


# ── Test Endpoint ─────────────────────────────────────────────────────
@app.get("/ping", tags=["Root"])
async def ping():
    """Simple ping endpoint for testing connectivity."""
    return {"ping": "pong", "timestamp": "2024-01-15T00:00:00Z"}


# ── Example Protected Endpoint ──────────────────────────────────────


@app.get("/api/v1/me", tags=["User"])
async def get_current_user_info(current_user: dict = Depends(get_current_user)):
    """Get current authenticated user information."""
    return {
        "user": {
            "id": current_user["id"],
            "email": current_user["email"],
            "name": current_user["name"],
            "role": current_user["role"],
        }
    }
