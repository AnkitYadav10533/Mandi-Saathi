"""Voice endpoints (Sarvam STT/TTS). Web voice uses browser speech as a free
fallback when Sarvam is in demo mode; these endpoints power live mode and the
IVR bridge. Responses are always provider-tagged — demo/error is never passed
off as real Sarvam audio."""
from fastapi import APIRouter, Depends, File, Form, UploadFile
from sqlalchemy.orm import Session

from ..database import get_db
from ..schemas import TTSRequest
from ..services import conversation, openai_llm, sarvam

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
    transcript = asr.get("transcript")
    if not transcript:
        return {
            "status": "stt_unavailable",
            "stt_provider": asr.get("provider"),
            "message": ("Speech recognition needs a Sarvam key. Use the text "
                        "box, or the browser's voice input."),
        }
    # Reply in the language the farmer actually spoke (Saaras detects it).
    reply_lang = asr.get("language_code") or language_code

    # Brain: OpenAI orchestrator (phrases in any language, pulls real numbers via
    # tools) when it's available and succeeds; otherwise the deterministic engine.
    conv = openai_llm.converse(db, transcript) if openai_llm.available() else {}
    if conv.get("provider") == "openai" and conv.get("reply"):
        reply, card, brain = conv["reply"], conv.get("card"), "openai"
        result = {"status": "ok", "reply": reply, "card": card,
                  "data_source": (card or {}).get("data_source"),
                  "is_demo_data": (card or {}).get("is_demo_data")}
    else:
        result = conversation.handle_message(
            db, text=transcript, session_id=session_id, language_code=reply_lang)
        reply, brain = result["reply"], "deterministic"

    tts_res = sarvam.text_to_speech(reply, reply_lang)
    result["transcript"] = transcript
    result["language_code"] = reply_lang
    result["brain"] = brain
    result["audio_base64"] = tts_res.get("audio_base64")
    result["tts_provider"] = tts_res.get("provider")
    return result
