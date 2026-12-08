"""Conversation manager: one shared code path for web chat, web voice, and IVR.

Keeps a per-session accumulated intent, asks for only the missing field (one at
a time), and once crop+quantity+village are known, produces the advisory via
advisory.build_advisory. Channels differ only in transport (text vs audio).
"""
from __future__ import annotations

import uuid

from sqlalchemy.orm import Session

from . import advisory, sarvam
from .intent import Intent, extract, merge
from ..models import ConversationSession

_QUESTIONS = {
    "crop": "आप किस फसल के बारे में पूछ रहे हैं? (जैसे आलू, गेहूँ, धान, सरसों, प्याज)",
    "quantity": "आपके पास कितनी मात्रा है? कृपया क्विंटल में बताएं।",
    "village": "आप किस जिले या गाँव में हैं? (जैसे बाराबंकी, लखनऊ, गोरखपुर)",
}
_ASK_ORDER = ["crop", "quantity", "village"]

PROGRESS_STEPS = [
    "आपकी फसल समझ रहे हैं",
    "पास की मंडियों के भाव देख रहे हैं",
    "भाड़ा और ख़र्च जोड़ रहे हैं",
    "बेचें या रुकें — आकलन",
    "आपकी सलाह तैयार कर रहे हैं",
]


def _load(db: Session, session_id: str | None) -> ConversationSession:
    if session_id:
        obj = db.get(ConversationSession, session_id)
        if obj:
            return obj
    # Honor a caller-supplied id (web passes None → random; IVR/Telegram pass a
    # stable id like "tg:<user>" and rely on it to resume context next turn).
    obj = ConversationSession(id=session_id or str(uuid.uuid4()), intent={})
    db.add(obj)
    db.flush()
    return obj


def _intent_from(obj: ConversationSession) -> Intent:
    data = obj.intent or {}
    kwargs = {k: data.get(k) for k in Intent().to_dict()}
    if not kwargs.get("intent"):
        kwargs["intent"] = "sell_or_hold"
    return Intent(**kwargs)


def handle_message(db: Session, *, text: str, session_id: str | None,
                   language_code: str = "hi-IN") -> dict:
    """Process one farmer turn. Returns a reply dict for any channel."""
    obj = _load(db, session_id)
    obj.language_code = language_code

    prev = _intent_from(obj)

    # Rules are authoritative (reliable for the supported crops/districts/units)
    # and may correct a prior value. The LLM only FILLS still-missing core fields
    # for messy free text — it never overrides a known value, and never sets
    # storage/ability_to_wait, which it tends to hallucinate and which swing the
    # verdict. (Honesty rule: the LLM must not invent a number or a fact.)
    current = merge(prev, extract(text))
    if sarvam.available():
        llm = sarvam.extract_intent_llm(text)
        data = llm.get("data") if isinstance(llm, dict) else None
        if data:
            guess = _intent_from_dict(data)
            for f in ("crop", "quantity_quintal", "village"):
                if not getattr(current, f) and getattr(guess, f) is not None:
                    setattr(current, f, getattr(guess, f))
    obj.intent = current.to_dict()

    missing = current.missing()
    if missing:
        field = next(f for f in _ASK_ORDER if f in missing)
        db.commit()
        return {
            "session_id": obj.id,
            "status": "need_more",
            "ask_field": field,
            "reply": _QUESTIONS[field],
            "intent": current.to_dict(),
            "progress": PROGRESS_STEPS[:1],
        }

    result = advisory.build_advisory(current, language_code=language_code)
    db.commit()
    return {
        "session_id": obj.id,
        "status": "ok",
        "reply": result["spoken_text"],
        "card": result["card"],
        "spoken_provider": result["spoken_provider"],
        "data_source": result["data_source"],
        "is_demo_data": result["is_demo_data"],
        "intent": current.to_dict(),
        "progress": PROGRESS_STEPS,
    }


def _intent_from_dict(d: dict) -> Intent:
    """Map the LLM extraction JSON onto an Intent."""
    storage = d.get("storage")
    return Intent(
        crop=d.get("crop"),
        quantity_quintal=d.get("quantity_quintal"),
        village=d.get("village"),
        storage=storage if storage in ("cold_store", "home", "none") else None,
        ability_to_wait=d.get("ability_to_wait"),
        intent=d.get("intent") or "sell_or_hold",
    )


def reset(db: Session, session_id: str) -> None:
    obj = db.get(ConversationSession, session_id)
    if obj:
        obj.intent = {}
        db.commit()
