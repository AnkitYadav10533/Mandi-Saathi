"""Save / list farmer advisories ("My Advice"). Stores only what the farmer
consented to; phone is optional and only kept when consent is given."""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import ConversationSession, SavedAdvice
from ..schemas import SaveAdviceRequest
from ..services import advisory
from ..services.intent import Intent

router = APIRouter(prefix="/api/advice", tags=["advice"])


@router.post("/save")
def save(req: SaveAdviceRequest, db: Session = Depends(get_db)) -> dict:
    sess = db.get(ConversationSession, req.session_id)
    if not sess or not sess.intent:
        raise HTTPException(404, "No consultation found for this session.")
    intent = Intent(**{k: sess.intent.get(k) for k in Intent().to_dict()})
    if intent.missing():
        raise HTTPException(400, "Consultation incomplete; nothing to save yet.")
    result = advisory.build_advisory(intent, language_code=sess.language_code)
    if result.get("status") != "ok":
        raise HTTPException(400, "Could not build advisory to save.")
    row = SavedAdvice(
        session_id=req.session_id,
        phone=req.phone if req.consent else None,
        crop=result["card"]["crop"],
        verdict=result["card"]["verdict"],
        card=result["card"],
        spoken_text=result["spoken_text"],
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return {"status": "saved", "id": row.id, "consent": req.consent}


@router.get("")
def list_advice(
    session_id: str | None = Query(None),
    db: Session = Depends(get_db),
) -> dict:
    stmt = select(SavedAdvice).order_by(SavedAdvice.created_at.desc())
    if session_id:
        stmt = stmt.where(SavedAdvice.session_id == session_id)
    rows = db.execute(stmt.limit(50)).scalars().all()
    return {"advice": [
        {
            "id": r.id, "crop": r.crop, "verdict": r.verdict,
            "session_id": r.session_id,
            "card": r.card, "spoken_text": r.spoken_text,
            "created_at": r.created_at.isoformat(),
        } for r in rows
    ]}


