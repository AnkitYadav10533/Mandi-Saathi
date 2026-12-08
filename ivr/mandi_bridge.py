#!/usr/bin/env python3
"""Asterisk AGI bridge: phone call <-> the SHARED KrishiSetu backend.

Called from the dialplan as:  AGI(mandi_bridge.py,${MS_REC})
where MS_REC is the basename of a recording at
/var/spool/asterisk/tmp/<MS_REC>.wav.

It POSTs that recording to the backend's /api/voice/ask (same endpoint the web
voice path can use), which runs Sarvam STT -> the same conversation engine the
website uses -> Sarvam TTS, and returns a base64 WAV + the reply text. We write
the audio where Asterisk can play it and set channel variables:

  MS_REPLY_FILE  -> sound name to Playback() (no extension), on success
  MS_STATUS      -> "stt_off" when the backend has no Sarvam key (DTMF fallback)

This keeps ONE recommendation code path across web, web-voice and IVR.

Install: copy to /var/lib/asterisk/agi-bin/mandi_bridge.py ; chmod +x ;
owned by the asterisk user. Needs Python 3 + `requests` in that environment.
Configure the backend URL via the MANDI_BACKEND_URL dialplan global (passed
through to this process' environment by FreePBX) or edit DEFAULT_BACKEND below.
"""
import base64
import os
import sys
import wave

try:
    import requests
except Exception:  # pragma: no cover
    requests = None

DEFAULT_BACKEND = "http://127.0.0.1:8010"
REC_DIR = "/var/spool/asterisk/tmp"
SOUND_DIR = "/var/lib/asterisk/sounds/custom"


def agi_read_env() -> dict:
    env = {}
    while True:
        line = sys.stdin.readline().strip()
        if not line:
            break
        if line.startswith("agi_") and ":" in line:
            k, v = line.split(":", 1)
            env[k.strip()] = v.strip()
    return env


def agi_set(name: str, value: str) -> None:
    # Asterisk reads commands on stdout and replies on stdin.
    sys.stdout.write(f'SET VARIABLE {name} "{value}"\n')
    sys.stdout.flush()
    sys.stdin.readline()


def agi_verbose(msg: str) -> None:
    safe = msg.replace('"', "'")
    sys.stdout.write(f'VERBOSE "{safe}" 1\n')
    sys.stdout.flush()
    sys.stdin.readline()


def main() -> None:
    agi_read_env()
    rec_name = sys.argv[1] if len(sys.argv) > 1 else ""
    backend = os.environ.get("MANDI_BACKEND_URL", DEFAULT_BACKEND)
    lang = os.environ.get("MANDI_LANG", "hi-IN")
    wav_path = os.path.join(REC_DIR, f"{rec_name}.wav")

    if requests is None:
        agi_verbose("mandi_bridge: python 'requests' not installed")
        agi_set("MS_STATUS", "error")
        return
    if not rec_name or not os.path.exists(wav_path):
        agi_verbose(f"mandi_bridge: recording missing: {wav_path}")
        agi_set("MS_STATUS", "error")
        return

    try:
        with open(wav_path, "rb") as f:
            files = {"file": (f"{rec_name}.wav", f, "audio/wav")}
            data = {"language_code": lang}
            r = requests.post(f"{backend}/api/voice/ask", files=files,
                              data=data, timeout=30)
        r.raise_for_status()
        payload = r.json()
    except Exception as e:
        agi_verbose(f"mandi_bridge: backend call failed: {e}")
        agi_set("MS_STATUS", "error")
        return

    if payload.get("status") == "stt_unavailable":
        # No Sarvam key on the backend -> let the dialplan use the DTMF menu.
        agi_verbose("mandi_bridge: STT unavailable (no Sarvam key) -> DTMF fallback")
        agi_set("MS_STATUS", "stt_off")
        return

    audio_b64 = payload.get("audio_base64")
    reply = payload.get("reply", "")
    agi_verbose(f"mandi_bridge: reply = {reply[:80]}")

    if not audio_b64:
        # Backend answered but TTS produced nothing (e.g. TTS error).
        agi_set("MS_STATUS", "notts")
        agi_set("MS_REPLY_TEXT", reply[:200])
        return

    os.makedirs(SOUND_DIR, exist_ok=True)
    out_wav = os.path.join(SOUND_DIR, f"{rec_name}-reply.wav")
    try:
        raw = base64.b64decode(audio_b64)
        with open(out_wav, "wb") as f:
            f.write(raw)
        _ensure_playable(out_wav)
    except Exception as e:
        agi_verbose(f"mandi_bridge: could not write reply audio: {e}")
        agi_set("MS_STATUS", "error")
        return

    # Asterisk Playback() takes the sound name without extension.
    agi_set("MS_REPLY_FILE", f"custom/{rec_name}-reply")
    agi_set("MS_STATUS", "ok")


def _ensure_playable(path: str) -> None:
    """Best-effort check that the WAV opens; Asterisk prefers 8kHz mono PCM.
    Resampling (if needed) is left to Asterisk's format converters.
    """
    try:
        with wave.open(path, "rb"):
            pass
    except Exception:
        pass


if __name__ == "__main__":
    main()
