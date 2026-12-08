"""Pydantic request/response schemas."""
from __future__ import annotations

from typing import Any, Optional

from pydantic import BaseModel, Field


class MessageRequest(BaseModel):
    text: str = Field(min_length=1, max_length=1000)
    session_id: Optional[str] = None
    language_code: str = "hi-IN"


class ResetRequest(BaseModel):
    session_id: str


class TTSRequest(BaseModel):
    text: str = Field(min_length=1, max_length=2500)
    language_code: str = "hi-IN"
    speaker: Optional[str] = None


class SaveAdviceRequest(BaseModel):
    session_id: str
    phone: Optional[str] = Field(default=None, max_length=20)
    consent: bool = False


class MessageResponse(BaseModel):
    session_id: str
    status: str
    reply: str
    ask_field: Optional[str] = None
    card: Optional[dict[str, Any]] = None
    spoken_provider: Optional[str] = None
    data_source: Optional[str] = None
    is_demo_data: Optional[bool] = None
    intent: Optional[dict[str, Any]] = None
    progress: list[str] = []
