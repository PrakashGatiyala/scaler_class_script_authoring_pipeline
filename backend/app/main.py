"""FastAPI application factory for the Class Script Authoring Pipeline."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api import briefs, exports, review, scripts, segments
from app.db import init_db
from app.services.review_service import ReviewError


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    yield


def create_app() -> FastAPI:
    app = FastAPI(
        title="Class Script Authoring Pipeline",
        version="0.1.0",
        lifespan=lifespan,
    )
    # Permissive CORS for local development (React dev server). Tighten for production.
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(briefs.router)
    app.include_router(scripts.router)
    app.include_router(segments.router)
    app.include_router(review.router)
    app.include_router(exports.router)

    @app.exception_handler(ReviewError)
    async def _review_error_handler(_request, exc: ReviewError):
        return JSONResponse(status_code=exc.status, content={"detail": exc.message})

    @app.get("/health", tags=["meta"])
    def health() -> dict[str, str]:
        return {"status": "ok"}

    return app


app = create_app()
