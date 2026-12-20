"""StudyMate AI — FastAPI Application Entrypoint."""

import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.config import get_settings
from app.database import Base, SessionLocal, engine, get_db_status
from app.models import entities  # noqa: F401 — ensure models register on Base.metadata
from app.routes import analytics, auth, chat, documents, flashcards, notes, planner, quizzes
from app.security import rate_limiter
from app.seed import seed_demo_data

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger("studymate")
settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings.upload_path  # Ensure uploads/ and vector_index/ exist
    try:
        Base.metadata.create_all(bind=engine)
        if settings.SEED_DEMO_DATA:
            with SessionLocal() as db:
                seed_demo_data(db)
        logger.info("StudyMate AI backend started (%s)", get_db_status()["dialect"])
    except Exception as exc:
        logger.error("Database initialization warning: %s", exc)
    yield


app = FastAPI(
    title="StudyMate AI API",
    description="Intelligent Study Assistant — Study Smarter. Learn Faster.",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def security_and_rate_limit_middleware(request: Request, call_next):
    # Global lightweight rate limit per client IP
    if not request.url.path.startswith("/api/health"):
        client_ip = request.client.host if request.client else "unknown"
        try:
            rate_limiter.check(f"global:{client_ip}", settings.RATE_LIMIT_PER_MINUTE, 60)
        except Exception as exc:
            return JSONResponse(status_code=429, content={"detail": getattr(exc, "detail", "Rate limit exceeded")})

    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    return response


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    logger.exception("Unhandled error on %s %s", request.method, request.url.path)
    return JSONResponse(status_code=500, content={"detail": "An internal server error occurred."})


@app.get("/", tags=["System"])
def root():
    return {
        "app": settings.APP_NAME,
        "tagline": "Study Smarter. Learn Faster.",
        "frontend_url": "http://127.0.0.1:5174",
        "api_docs": "http://127.0.0.1:8008/docs",
        "health": "http://127.0.0.1:8008/api/health",
    }


@app.get("/api/health", tags=["System"])
def health_check():
    db_info = get_db_status()
    return {
        "app": settings.APP_NAME,
        "tagline": "Study Smarter. Learn Faster.",
        "status": "ok" if db_info["connected"] else "degraded",
        "database": db_info,
        "providers_configured": {
            "openai": settings.is_provider_configured("openai"),
            "claude": settings.is_provider_configured("claude"),
            "gemini": settings.is_provider_configured("gemini"),
            "demo": True,
        },
    }


app.include_router(auth.router)
app.include_router(chat.router)
app.include_router(documents.router)
app.include_router(notes.router)
app.include_router(quizzes.router)
app.include_router(flashcards.router)
app.include_router(planner.router)
app.include_router(analytics.router)
