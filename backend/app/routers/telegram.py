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

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from ..config import get_settings
from ..database import get_db
from ..services import farmer

router = APIRouter(prefix="/api/telegram", tags=["telegram"])


class LinkConfirmRequest(BaseModel):
    token: str = Field(min_length=4, max_length=16)
    website_assertion: str = Field(min_length=20, max_length=2048)


@router.get("/status")
def status() -> dict:
    s = get_settings()
    return {"telegram": "live" if s.telegram_enabled else "not_configured",
            "account_linking": "ready" if s.website_link_signing_key else "not_configured"}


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
