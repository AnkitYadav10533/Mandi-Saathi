"""KrishiSetu Mandi Saathi — FastAPI entrypoint.

Run:  uvicorn app.main:app --reload --port 8000  (from the backend/ directory)
Docs: http://localhost:8000/docs
"""
from __future__ import annotations

import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .config import get_settings
from .database import init_db
from .routers import (advice, conversation, freshness, health, mandi, schemes, telegram,
                      tools, voice)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("mandi_saathi")

settings = get_settings()

app = FastAPI(
    title="KrishiSetu Mandi Saathi API",
    version="0.1.0",
    description="Voice-first sell/hold/split advisory for farmers.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

for r in (health.router, conversation.router, freshness.router, mandi.router,
          schemes.router, voice.router, advice.router, telegram.router,
          tools.router):
    app.include_router(r)


@app.on_event("startup")
def _startup() -> None:
    init_db()
    logger.info(
        "Mandi Saathi up. Sarvam=%s  Agmarknet=%s",
        "live" if settings.sarvam_enabled else "demo",
        "live" if settings.agmarknet_enabled else "sample",
    )


@app.get("/")
def root() -> dict:
    return {"service": "KrishiSetu Mandi Saathi", "docs": "/docs",
            "health": "/api/health"}
