"""Telegram-native farmer profiles + secure website account linking.

A farmer who opens the Telegram bot gets a profile keyed by their Telegram user
id — no website account needed. Optional personal details are persisted only
after the farmer grants consent_store. Website linking uses a short-lived,
single-use token the farmer generates in Telegram and enters while logged in to
the website, so neither side is matched automatically by name or phone.
"""
from __future__ import annotations

import datetime as dt
import secrets

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from ..models import (AccountLinkToken, ConversationSession, FarmerProfile,
                      SavedAdvice, TelegramStartLink)

LINK_TOKEN_TTL_MIN = 15


def session_id_for(telegram_id: str | int) -> str:
    """The shared ConversationSession id for a Telegram farmer."""
    return f"tg:{telegram_id}"


def get_or_create(db: Session, telegram_id: str | int) -> FarmerProfile:
    tid = str(telegram_id)
    obj = db.get(FarmerProfile, tid)
    if obj is None:
        obj = FarmerProfile(telegram_id=tid, crops=[])
        db.add(obj)
        db.flush()
    return obj


def set_language(db: Session, telegram_id: str | int, language_code: str) -> None:
    p = get_or_create(db, telegram_id)
    p.language_code = language_code
    db.commit()


def set_consent(db: Session, telegram_id: str | int, *, store: bool | None = None,
                notify: bool | None = None) -> None:
    p = get_or_create(db, telegram_id)
    if store is not None:
        p.consent_store = store
    if notify is not None:
        p.consent_notify = notify
    db.commit()


def update_fields(db: Session, telegram_id: str | int, **fields) -> FarmerProfile:
    """Persist optional profile details — caller must have checked consent_store."""
    p = get_or_create(db, telegram_id)
    for k, v in fields.items():
        if hasattr(p, k) and v is not None:
            setattr(p, k, v)
    db.commit()
    return p


def seed_session_from_profile(db: Session, telegram_id: str | int) -> None:
    """Pre-fill the farmer's ConversationSession with stored village/crop so they
    don't re-enter them. Only when they consented to storing those details."""
    p = db.get(FarmerProfile, str(telegram_id))
    if not p or not p.consent_store:
        return
    sid = session_id_for(telegram_id)
    sess = db.get(ConversationSession, sid)
    if sess is None:
        sess = ConversationSession(id=sid, intent={}, language_code=p.language_code)
        db.add(sess)
    intent = dict(sess.intent or {})
    if not intent.get("village") and p.village:
        intent["village"] = p.village
    if not intent.get("crop") and p.crops:
        intent["crop"] = p.crops[0]
    sess.intent = intent
    db.commit()


def delete_all_data(db: Session, telegram_id: str | int) -> dict:
    """Full data deletion: profile, conversation session, saved advice, tokens."""
    tid = str(telegram_id)
    sid = session_id_for(tid)
    advice = db.execute(
        select(SavedAdvice).where(SavedAdvice.session_id == sid)
    ).scalars().all()
    for a in advice:
        db.delete(a)
    sess = db.get(ConversationSession, sid)
    if sess:
        db.delete(sess)
    for t in db.execute(
        select(AccountLinkToken).where(AccountLinkToken.telegram_id == tid)
    ).scalars().all():
        db.delete(t)
    p = db.get(FarmerProfile, tid)
    if p:
        db.delete(p)
    db.commit()
    return {"deleted_advice": len(advice), "deleted_profile": p is not None}


def consume_website_start_link(db: Session, token: str,
                               telegram_id: str | int) -> str:
    now = dt.datetime.now(dt.timezone.utc)
    row = db.execute(update(TelegramStartLink).where(
        TelegramStartLink.token == token,
        TelegramStartLink.used.is_(False),
        TelegramStartLink.expires_at > now,
    ).values(used=True).returning(TelegramStartLink.website_user_id)).first()
    if not row:
        return "invalid"
    p = get_or_create(db, telegram_id)
    if p.linked_user_id and p.linked_user_id != row[0]:
        db.rollback()
        return "already_linked"
    p.linked_user_id = row[0]
    db.commit()
    return "linked"


# --- website account linking ------------------------------------------------

def start_link(db: Session, telegram_id: str | int) -> str:
    """Create a fresh single-use linking token for this Telegram farmer."""
    tid = str(telegram_id)
    # Invalidate any earlier unused tokens for this farmer.
    for t in db.execute(
        select(AccountLinkToken).where(
            AccountLinkToken.telegram_id == tid, AccountLinkToken.used == False)  # noqa: E712
    ).scalars().all():
        db.delete(t)
    token = secrets.token_hex(8).upper()  # 16 hex chars; AccountLinkToken allows 16
    db.add(AccountLinkToken(token=token, telegram_id=tid))
    db.commit()
    return token


def confirm_link(db: Session, token: str, website_user_id: str) -> dict:
    """Consume a token (website side, user logged in) and link the accounts.

    Returns {"status": "linked"|"invalid"|"expired"|"used", ...}.
    """
    t = db.get(AccountLinkToken, (token or "").strip().upper())
    if t is None:
        return {"status": "invalid"}
    if t.used:
        return {"status": "used"}
    age = dt.datetime.now(dt.timezone.utc) - _aware(t.created_at)
    if age > dt.timedelta(minutes=LINK_TOKEN_TTL_MIN):
        return {"status": "expired"}
    p = get_or_create(db, t.telegram_id)
    p.linked_user_id = str(website_user_id)
    t.used = True
    db.commit()
    return {"status": "linked", "telegram_id": t.telegram_id,
            "website_user_id": str(website_user_id)}


def _aware(d: dt.datetime) -> dt.datetime:
    # SQLite round-trips naive datetimes; treat them as UTC.
    return d if d.tzinfo else d.replace(tzinfo=dt.timezone.utc)
