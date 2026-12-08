"""Website-side endpoints for Telegram farmer linking.

The bot itself runs as a separate long-poll process (app.telegram_bot) and needs
no HTTP; these endpoints exist only so a logged-in website user can securely
confirm an account link using the one-time code the farmer generated in Telegram.
"""
import base64
import hashlib
import hmac
import json
import time
import datetime as dt
import secrets

import httpx
from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from ..config import get_settings
from ..database import get_db
from ..models import TelegramStartLink
from ..services import farmer

router = APIRouter(prefix="/api/telegram", tags=["telegram"])


class StartLinkRequest(BaseModel):
    consent: bool = False


class LinkConfirmRequest(BaseModel):
    token: str = Field(min_length=4, max_length=16)
    website_assertion: str = Field(min_length=20, max_length=2048)


@router.get("/status")
def status() -> dict:
    s = get_settings()
    return {"telegram": "live" if s.telegram_enabled else "not_configured",
            "account_linking": "ready" if s.website_link_signing_key else "not_configured"}


@router.post("/start-link")
def start_link(req: StartLinkRequest, authorization: str = Header(default=""),
               db: Session = Depends(get_db)) -> dict:
    s = get_settings()
    if not req.consent:
        raise HTTPException(400, "Explicit account-link consent is required")
    if not (s.telegram_enabled and s.supabase_url and s.supabase_publishable_key):
        raise HTTPException(503, "Telegram linking is not configured")
    if not authorization.lower().startswith("bearer "):
        raise HTTPException(401, "Sign in again to continue")
    try:
        response = httpx.get(
            f"{s.supabase_url.rstrip('/')}/auth/v1/user",
            headers={"apikey": s.supabase_publishable_key,
                     "Authorization": authorization}, timeout=8)
        response.raise_for_status()
        website_user_id = response.json()["id"]
    except (httpx.HTTPError, KeyError, ValueError):
        raise HTTPException(401, "Your sign-in session could not be verified") from None
    token = secrets.token_urlsafe(24)
    db.add(TelegramStartLink(
        token=token, website_user_id=website_user_id,
        expires_at=dt.datetime.now(dt.timezone.utc) + dt.timedelta(minutes=5)))
    db.commit()
    return {"url": f"https://t.me/{s.telegram_bot_username}?start=link_{token}",
            "expires_in_seconds": 300}


@router.post("/link/confirm")
def link_confirm(req: LinkConfirmRequest, db: Session = Depends(get_db)) -> dict:
    """Consume a Telegram code plus short-lived assertion from authenticated web auth."""
    key = get_settings().website_link_signing_key.encode()
    if not key:
        raise HTTPException(503, "Website account linking is not configured")
    try:
        head, body, signature = req.website_assertion.split(".")
        signed = f"{head}.{body}".encode()
        expected = base64.urlsafe_b64encode(hmac.new(key, signed, hashlib.sha256).digest()).decode().rstrip("=")
        if not hmac.compare_digest(signature, expected):
            raise ValueError
        claims = json.loads(base64.urlsafe_b64decode(body + "=" * (-len(body) % 4)))
        if (claims.get("aud") != "krishisetu-telegram-link" or claims.get("consent") is not True
                or not isinstance(claims.get("sub"), str) or not claims["sub"]
                or claims.get("telegram_token", "").upper() != req.token.strip().upper()
                or not isinstance(claims.get("exp"), int) or claims["exp"] < time.time()
                or claims["exp"] > time.time() + 300):
            raise ValueError
    except (ValueError, TypeError, KeyError, json.JSONDecodeError):
        raise HTTPException(401, "Invalid or expired account-link confirmation") from None
    return farmer.confirm_link(db, req.token, claims["sub"])
