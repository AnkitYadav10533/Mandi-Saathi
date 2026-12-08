"""Voice endpoints (Sarvam STT/TTS). Web voice uses browser speech as a free
fallback when Sarvam is in demo mode; these endpoints power live mode and the
IVR bridge. Responses are always provider-tagged — demo/error is never passed
off as real Sarvam audio."""
from fastapi import APIRouter, Depends, File, Form, UploadFile
from sqlalchemy.orm import Session

from ..database import get_db
from ..schemas import TTSRequest
from ..services import conversation, sarvam

router = APIRouter(prefix="/api/voice", tags=["voice"])


@router.get("/status")
def status() -> dict:
    return {"sarvam": "live" if sarvam.available() else "demo"}


@router.post("/stt")
async def stt(
    file: UploadFile = File(...),
    language_code: str = Form("hi-IN"),
) -> dict:
    audio = await file.read()
    return sarvam.speech_to_text(audio, filename=file.filename or "audio.wav",
                                 language_code=language_code)


@router.post("/tts")
def tts(req: TTSRequest) -> dict:
    return sarvam.text_to_speech(req.text, req.language_code, req.speaker)


@router.post("/ask")
async def ask(
    file: UploadFile = File(...),
    session_id: str | None = Form(None),
    language_code: str = Form("hi-IN"),
    db: Session = Depends(get_db),
) -> dict:
    """Audio in -> transcript -> shared conversation -> advisory (+ TTS audio).

    Used by the IVR bridge and by web voice in Sarvam live mode. If STT is in
    demo mode (no key), returns a clear message to use the text/browser path.
    """
    audio = await file.read()
    asr = sarvam.speech_to_text(audio, filename=file.filename or "audio.wav",
                                language_code=language_code)
    if not asr.get("transcript"):
        return {
            "status": "stt_unavailable",
            "stt_provider": asr.get("provider"),
            "message": ("Speech recognition needs a Sarvam key. Use the text "
                        "box, or the browser's voice input."),
        }
    result = conversation.handle_message(
        db, text=asr["transcript"], session_id=session_id,
        language_code=language_code,
    )
    tts_res = sarvam.text_to_speech(result["reply"], language_code)
    result["transcript"] = asr["transcript"]
    result["audio_base64"] = tts_res.get("audio_base64")
    result["tts_provider"] = tts_res.get("provider")
    return result
