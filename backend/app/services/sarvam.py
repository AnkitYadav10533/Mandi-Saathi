"""Sarvam AI integration: chat (phrasing + extraction), STT, TTS.

Verified contract (docs.sarvam.ai, 2026-12-08):
  chat  POST {base}/v2/chat/completions   model=sarvam-105b
  stt   POST {base}/speech-to-text        multipart, model=saaras:v4
  tts   POST {base}/text-to-speech        json, model=bulbul:v3, returns base64 audios[]
Auth header for all: `api-subscription-key: <key>`.

DEMO MODE: when SARVAM_API_KEY is unset, every function returns a result flagged
`"provider": "demo"`. The app never presents demo output as real Sarvam output,
and the deterministic engine + templates keep the product fully functional
without any key. On a live-mode API failure we return a `provider: "error"`
result — never a fabricated success.
"""
from __future__ import annotations

import base64
import mimetypes
import json
from typing import Any, Optional

import httpx

from ..config import get_settings

_TIMEOUT = 20.0


def _headers() -> dict[str, str]:
    return {"api-subscription-key": get_settings().sarvam_api_key}


def available() -> bool:
    return get_settings().sarvam_enabled


# --------------------------------------------------------------------------- #
# Chat
# --------------------------------------------------------------------------- #
def chat(messages: list[dict], *, temperature: float = 0.2,
         response_json: bool = False) -> dict:
    """Low-level chat call. Returns {"provider","text","raw"|"error"}."""
    s = get_settings()
    if not s.sarvam_enabled:
        return {"provider": "demo", "text": None}
    body: dict[str, Any] = {
        "model": s.sarvam_chat_model,
        "messages": messages,
        "temperature": temperature,
    }
    if response_json:
        body["response_format"] = {"type": "json_object"}
    try:
        r = httpx.post(f"{s.sarvam_base_url}/v2/chat/completions",
                       headers={**_headers(), "Content-Type": "application/json"},
                       json=body, timeout=_TIMEOUT)
        r.raise_for_status()
        data = r.json()
        text = data["choices"][0]["message"].get("content")
        return {"provider": "sarvam", "text": text, "raw": data}
    except Exception as e:  # never fake a success
        return {"provider": "error", "text": None, "error": str(e)}


def inspect_produce_image(image_bytes: bytes, *, language_code: str = "hi-IN",
                          crop_hint: str | None = None) -> dict:
    """Describe visible produce quality with Sarvam's configured vision model.

    The model reports visible evidence only. It does not estimate remaining
    shelf-life; that requires crop-specific conditions and supporting data.
    """
    s = get_settings()
    if not s.sarvam_enabled:
        return {"provider": "not_configured"}
    language = "Hindi" if language_code == "hi-IN" else "English"
    prompt = (
        "Inspect this photo of harvested produce. Return one JSON object only, "
        "with keys: crop_key (one of potato,onion,tomato,wheat,paddy,mustard,other,uncertain), "
        "image_usable (boolean), visual_condition (good,watch,sell_soon,uncertain), "
        "maturity_stage (firm_ripe,mature_green,overripe,unripe,unknown), "
        "visible_signs (array of at most 4 short strings), and note (one short sentence). "
        "Use only visible evidence. Do not infer hidden/internal rot, food safety, "
        "or remaining days. If unclear or not produce, use uncertain and image_usable=false. "
        f"Write visible_signs and note in {language}. Farmer crop selection: "
        f"{crop_hint or 'not provided'}. A farmer selection is a hint, not proof."
    )
    import base64
    body = {
        "model": s.sarvam_vision_model,
        "messages": [{"role": "user", "content": [
            {"type": "text", "text": prompt},
            {"type": "image_url", "image_url": {
                "url": "data:image/jpeg;base64," + base64.b64encode(image_bytes).decode("ascii")}},
        ]}],
        "temperature": 0,
        "response_format": {"type": "json_object"},
    }
    try:
        r = httpx.post(f"{s.sarvam_base_url}/v2/chat/completions",
                       headers={**_headers(), "Content-Type": "application/json"},
                       json=body, timeout=35.0)
        r.raise_for_status()
        text = r.json()["choices"][0]["message"].get("content")
        if not isinstance(text, str):
            return {"provider": "error"}
        data = json.loads(text)
        return {"provider": "sarvam", "data": data}
    except Exception as e:
        return {"provider": "error", "error": str(e)}


def phrase_advisory(advisory_facts: dict, language_code: str = "hi-IN") -> dict:
    """Ask the LLM to phrase the advisory in simple farmer language.

    The system prompt forbids changing numbers or adding claims. Returns the
    phrased text, or provider=demo/error so the caller falls back to templates.
    """
    system = (
        "You are KrishiSetu Mandi Saathi, an agricultural advisor for Indian "
        "farmers. You will be given a JSON of a crop-selling recommendation that "
        "was computed by a deterministic engine. Rephrase it as a short, warm, "
        "spoken reply in simple Hindi (Awadhi-friendly). RULES: do not change, "
        "add, or round any number differently than given; do not invent prices, "
        "schemes, dates, or guarantees; if a value is missing, do not make one "
        "up. Keep it under 70 words. Speak directly to the farmer."
    )
    user = json.dumps(advisory_facts, ensure_ascii=False)
    return chat(
        [{"role": "system", "content": system},
         {"role": "user", "content": user}],
        temperature=0.3,
    )


def extract_intent_llm(text: str) -> dict:
    """LLM-based extraction of crop/qty/village/intent as JSON. provider-tagged."""
    system = (
        "Extract farming-sale details from the farmer's message. Return ONLY a "
        "JSON object with keys: crop (english canonical: potato/wheat/paddy/"
        "mustard/onion or null), quantity_quintal (number or null), village "
        "(string or null), storage (one of cold_store/home/none/null), "
        "ability_to_wait (true/false/null), intent (sell_or_hold/price_check/"
        "scheme/other). Do not guess values that are not present; use null."
    )
    res = chat(
        [{"role": "system", "content": system},
         {"role": "user", "content": text}],
        temperature=0.0, response_json=True,
    )
    if res.get("text"):
        try:
            res["data"] = json.loads(res["text"])
        except json.JSONDecodeError:
            res["data"] = None
    return res


# --------------------------------------------------------------------------- #
# Speech-to-text (Saaras)
# --------------------------------------------------------------------------- #
def speech_to_text(audio_bytes: bytes, filename: str = "audio.wav",
                   language_code: str = "hi-IN") -> dict:
    """Transcribe audio. Returns {"provider","transcript","language_code"?,"error"?}."""
    s = get_settings()
    if not s.sarvam_enabled:
        return {"provider": "demo", "transcript": None}
    try:
        content_type = "audio/webm" if filename.lower().endswith(".webm") else (mimetypes.guess_type(filename)[0] or "application/octet-stream")
        files = {"file": (filename, audio_bytes, content_type)}
        data = {"model": s.sarvam_stt_model, "language_code": language_code}
        r = httpx.post(f"{s.sarvam_base_url}/speech-to-text",
                       headers=_headers(), files=files, data=data, timeout=_TIMEOUT)
        r.raise_for_status()
        j = r.json()
        return {"provider": "sarvam", "transcript": j.get("transcript"),
                "language_code": j.get("language_code")}
    except Exception as e:
        return {"provider": "error", "transcript": None, "error": str(e)}


# --------------------------------------------------------------------------- #
# Text-to-speech (Bulbul)
# --------------------------------------------------------------------------- #
def text_to_speech(text: str, language_code: str = "hi-IN",
                   speaker: Optional[str] = None) -> dict:
    """Synthesize speech. Returns {"provider","audio_base64"?,"error"?}.

    In demo mode returns provider=demo with no audio, so the web client falls
    back to the browser's built-in speechSynthesis (free, no key).
    """
    s = get_settings()
    if not s.sarvam_enabled:
        return {"provider": "demo", "audio_base64": None}
    body: dict[str, Any] = {
        "text": text[:2500],
        "language_code": language_code,
        "model": s.sarvam_tts_model,
    }
    if speaker:
        body["speaker"] = speaker
    try:
        r = httpx.post(f"{s.sarvam_base_url}/text-to-speech",
                       headers={**_headers(), "Content-Type": "application/json"},
                       json=body, timeout=_TIMEOUT)
        r.raise_for_status()
        audios = r.json().get("audios") or []
        return {"provider": "sarvam", "audio_base64": audios[0] if audios else None}
    except Exception as e:
        return {"provider": "error", "audio_base64": None, "error": str(e)}
