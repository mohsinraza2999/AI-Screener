from contextlib import asynccontextmanager
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.api.routes import health, screening
from app.core.config import settings
from app.core.logger import get_logger
from app.services.nlp.embeddings import load_embedding_model
from app.services.nlp.get_skills import load_nlp_model
from app.services.screening import Screener

logger = get_logger(__name__)
FRONTEND_DIR = Path(__file__).resolve().parents[2] / "frontend"


@asynccontextmanager
async def lifespan(app: FastAPI):
    try:
        nlp_model = load_nlp_model()
        embedding_model = load_embedding_model(settings.EMBEDDING_MODEL)
    except Exception:
        logger.exception("Application model initialization failed")
        raise

    llm_executor = ThreadPoolExecutor(max_workers=settings.LLM_MAX_CONCURRENCY)
    app.state.screener = Screener(nlp_model, embedding_model, llm_executor)
    logger.info("AI Screener models loaded")
    try:
        yield
    finally:
        llm_executor.shutdown(wait=True)
        logger.info("AI Screener stopped")


def create_app() -> FastAPI:
    app = FastAPI(
        title="AI Screener",
        description="AI-powered CV and Job Description screener",
        version="1.0.0",
        lifespan=lifespan,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(health.router, tags=["health"])
    app.include_router(screening.router, tags=["Screening"])
    app.mount("/static", StaticFiles(directory=str(FRONTEND_DIR)), name="static")

    @app.get("/")
    def read_index() -> FileResponse:
        return FileResponse(FRONTEND_DIR / "index.html")

    return app


app = create_app()
