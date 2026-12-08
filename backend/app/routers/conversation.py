from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from ..database import get_db
from ..schemas import MessageRequest, MessageResponse, ResetRequest
from ..services import conversation

router = APIRouter(prefix="/api/conversation", tags=["conversation"])


@router.post("/message", response_model=MessageResponse)
def message(req: MessageRequest, db: Session = Depends(get_db)) -> MessageResponse:
    result = conversation.handle_message(
        db, text=req.text, session_id=req.session_id,
        language_code=req.language_code,
    )
    return MessageResponse(**result)


@router.post("/reset")
def reset(req: ResetRequest, db: Session = Depends(get_db)) -> dict:
    conversation.reset(db, req.session_id)
    return {"status": "ok", "session_id": req.session_id}


@router.get("/progress-steps")
def progress_steps() -> dict:
    return {"steps": conversation.PROGRESS_STEPS}
