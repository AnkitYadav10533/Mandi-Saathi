"""Database models. Structured for an easy PostgreSQL migration (no SQLite-only
column types; JSON stored as text columns via the JSON type)."""
from __future__ import annotations

import datetime as dt

from sqlalchemy import JSON, Boolean, DateTime, Float, Integer, String, Text, UniqueConstraint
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


class FarmerProfile(Base):
    """A Telegram-native farmer identity. The farmer can use the bot fully with
    just this — no website account required. Optional personal details
    (name/village/crops/qty) are stored ONLY after consent_store is granted."""
    __tablename__ = "farmer_profiles"

    # Telegram's authenticated user id (as string) is the external identity.
    telegram_id: Mapped[str] = mapped_column(String(32), primary_key=True)
    language_code: Mapped[str] = mapped_column(String(12), default="hi-IN")
    name: Mapped[str | None] = mapped_column(String(80), nullable=True)
    village: Mapped[str | None] = mapped_column(String(80), nullable=True)
    crops: Mapped[list] = mapped_column(JSON, default=list)
    land_qty: Mapped[float | None] = mapped_column(Float, nullable=True)
    consent_store: Mapped[bool] = mapped_column(Boolean, default=False)
    consent_notify: Mapped[bool] = mapped_column(Boolean, default=False)
    linked_user_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    # transient UI state, e.g. "await_profile_name"; null when idle
    ui_state: Mapped[str | None] = mapped_column(String(32), nullable=True)
    created_at: Mapped[dt.datetime] = mapped_column(DateTime, default=_now)
    updated_at: Mapped[dt.datetime] = mapped_column(DateTime, default=_now, onupdate=_now)


class AccountLinkToken(Base):
    """Short-lived, single-use token to link a Telegram farmer to a website
    account. Generated in Telegram (proves control of the chat); consumed on the
    website while logged in (proves control of the account). Never auto-matched
    by name or phone."""
    __tablename__ = "account_link_tokens"

    token: Mapped[str] = mapped_column(String(16), primary_key=True)
    telegram_id: Mapped[str] = mapped_column(String(32), index=True)
    used: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[dt.datetime] = mapped_column(DateTime, default=_now)


class TransportPoolMember(Base):
    """Anonymous opt-in quantity for a crop/mandi/date transport pool."""
    __tablename__ = "transport_pool_members"
    __table_args__ = (UniqueConstraint(
        "participant_key_hash", "crop_key", "mandi_key", "travel_date",
        name="uq_transport_member_group"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    participant_key_hash: Mapped[str] = mapped_column(String(64), index=True)
    crop_key: Mapped[str] = mapped_column(String(40), index=True)
    mandi_key: Mapped[str] = mapped_column(String(100), index=True)
    mandi_name: Mapped[str] = mapped_column(String(100))
    travel_date: Mapped[str] = mapped_column(String(10), index=True)
    quantity_q: Mapped[float] = mapped_column(Float)
    created_at: Mapped[dt.datetime] = mapped_column(DateTime, default=_now)
    updated_at: Mapped[dt.datetime] = mapped_column(DateTime, default=_now, onupdate=_now)


class TelegramStartLink(Base):
    """Single-use website-authenticated Telegram deep-link handoff."""
    __tablename__ = "telegram_start_links"

    token: Mapped[str] = mapped_column(String(40), primary_key=True)
    website_user_id: Mapped[str] = mapped_column(String(64), index=True)
    expires_at: Mapped[dt.datetime] = mapped_column(DateTime)
    used: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[dt.datetime] = mapped_column(DateTime, default=_now)
