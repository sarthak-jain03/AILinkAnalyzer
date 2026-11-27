from __future__ import annotations

import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, RedirectResponse

from app.config import settings
from app.schemas import ErrorResponse, LinkAnalysisRequest, LinkAnalysisResponse
from app.services.analysis_service import run_link_analysis
from app.utils.errors import AppError

logging.basicConfig(level=settings.log_level.upper(), format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger("app")

app = FastAPI(
    title="AI-Powered Website Link Analysis API",
    version="1.0.0",
    description="Analyses a website URL using an LLM and returns competitor, SEO, services, and audience insights.",
)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


def _error_response(status: int, code: str, message: str, website: str | None = None):
    body = ErrorResponse(website=website, error={"code": code, "message": message})
    return JSONResponse(status_code=status, content=body.model_dump())


@app.exception_handler(AppError)
async def handle_app_error(request: Request, exc: AppError):
    logger.warning("%s: %s", exc.code, exc.message)
    return _error_response(exc.status_code, exc.code, exc.message)


@app.exception_handler(RequestValidationError)
async def handle_validation_error(request: Request, exc: RequestValidationError):
    return _error_response(422, "INVALID_REQUEST", "Request body must be JSON with a 'url' field.")


@app.exception_handler(Exception)
async def handle_unexpected_error(request: Request, exc: Exception):
    logger.exception("Unhandled error")
    return _error_response(500, "INTERNAL_ERROR", "An unexpected error occurred.")


@app.get("/", include_in_schema=False)
async def root():
    return RedirectResponse("/docs")


@app.get("/health")
async def health():
    return {"status": "ok", "model": settings.llm_model}


@app.post("/link-analysis", response_model=LinkAnalysisResponse)
async def link_analysis(payload: LinkAnalysisRequest):
    return await run_link_analysis(payload.url, force_refresh=payload.force_refresh)
