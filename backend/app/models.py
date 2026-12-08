"""Database models. Structured for an easy PostgreSQL migration (no SQLite-only
column types; JSON stored as text columns via the JSON type)."""
from __future__ import annotations

import datetime as dt

from sqlalchemy import JSON, DateTime, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from .database import Base


def _now() -> dt.datetime:
    return dt.datetime.now(dt.timezone.utc)


class ConversationSession(Base):
    __tablename__ = "conversation_sessions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    language_code: Mapped[str] = mapped_column(String(12), default="hi-IN")
    intent: Mapped[dict] = mapped_column(JSON, default=dict)   # accumulated Intent
    created_at: Mapped[dt.datetime] = mapped_column(DateTime, default=_now)
    updated_at: Mapped[dt.datetime] = mapped_column(DateTime, default=_now, onupdate=_now)


class SavedAdvice(Base):
    __tablename__ = "saved_advice"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    session_id: Mapped[str] = mapped_column(String(36), index=True)
    phone: Mapped[str | None] = mapped_column(String(20), nullable=True)
    crop: Mapped[str] = mapped_column(String(40))
    verdict: Mapped[str] = mapped_column(String(24))
    card: Mapped[dict] = mapped_column(JSON)
    spoken_text: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[dt.datetime] = mapped_column(DateTime, default=_now)
