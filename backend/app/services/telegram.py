"""Telegram farmer bot — a channel on the SAME backend, not a second assistant.

Design:
- `handle_update(db, update)` is pure logic: it takes one Telegram update dict
  and returns a list of `Reply` objects. No network here, so every acceptance
  test exercises it directly without a bot token.
- `run()` is the thin transport: long-poll getUpdates over httpx (no public
  webhook needed, works behind NAT), dispatch to `handle_update`, send replies.

All farmer questions route through `conversation.handle_message` (the shared
sell/hold/split engine), `mandi_data` and `scheme` — identical to web + IVR.
Telegram's authenticated user id is the farmer's identity; no website account is
required. Optional personal details persist only after consent.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass, field

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import get_settings
from ..database import SessionLocal
from ..models import FarmerProfile, SavedAdvice
from . import conversation, farmer, openai_llm, scheme
from .mandi_data import nearby_quotes, resolve_crop
from .recommendation import CostAssumptions, compute_mandi_net

log = logging.getLogger("mandi_saathi.telegram")

# Short rolling per-farmer chat history for the OpenAI brain (ephemeral; resets
# on bot restart — fine for continuity within a session). ponytail: in-memory
# dict, move to the DB only if cross-restart memory is actually needed.
_HISTORY: dict[str, list[dict]] = {}

# Languages we can honestly serve. Awadhi/Bhojpuri speakers are served via the
# Hindi model (Sarvam has no distinct Awadhi code); we say so rather than claim
# a separate capability.
LANGUAGES = {"hi-IN": "हिंदी", "en-IN": "English"}
DEFAULT_LANG = "hi-IN"

COMMANDS = ["start", "help", "profile", "language", "myadvice",
            "mandi", "schemes", "disconnect", "link"]

# Shown in Telegram's command menu (the "/" button). Hindi, farmer-friendly.
COMMAND_MENU = [
    ("start", "शुरू करें / बेचें या रुकें?"),
    ("mandi", "मंडी भाव देखें"),
    ("schemes", "सरकारी योजनाएँ"),
    ("myadvice", "पिछली सलाह"),
    ("profile", "मेरी जानकारी"),
    ("language", "भाषा बदलें"),
    ("help", "मदद"),
    ("disconnect", "मेरा डेटा हटाएँ"),
]


@dataclass
class Reply:
    text: str
    # inline keyboard: list of rows, each a list of (label, callback_data)
    keyboard: list[list[tuple[str, str]]] | None = None


# --- tiny i18n (hi/en) ------------------------------------------------------
T = {
    "hi-IN": {
        "welcome_new": (
            "🙏 नमस्ते! मैं *कृषिसेतु मंडी साथी* हूँ।\n\n"
            "मैं बताता हूँ — *आज बेचें या रुकें?* — मंडी भाव, भाड़ा, और सरकारी "
            "योजना के साथ, आपकी अपनी फसल के लिए।\n\n"
            "कोई वेबसाइट खाता ज़रूरी नहीं। पहले अपनी भाषा चुनिए:"),
        "welcome_back": "🙏 वापसी पर स्वागत है! सीधे अपना सवाल पूछिए, या /help देखें।",
        "choose_language": "भाषा चुनिए:",
        "language_set": "भाषा सेट हो गई: *हिंदी*\n(अवधी/भोजपुरी बोलने वाले भी हिंदी में पूछ सकते हैं।)",
        "privacy": (
            "🔒 *आपकी निजता*\n\n"
            "आपके सवाल का जवाब देने के लिए मैं फसल, मात्रा और जिला पूछता हूँ — "
            "यह उसी समय के काम के लिए है।\n\n"
            "क्या मैं आपकी *फसल और जिला सहेज लूँ* ताकि अगली बार दोबारा न पूछना पड़े? "
            "यह वैकल्पिक है — आप बिना सहेजे भी पूरा उपयोग कर सकते हैं।\n\n"
            "आपकी बातचीत और सलाह Telegram ID से जुड़ी रहती है ताकि संदर्भ बना रहे; "
            "/disconnect से सब मिटा सकते हैं।\n\n"
            "_मैं कभी आधार, बैंक पासवर्ड या OTP नहीं माँगता।_"),
        "consent_saved": "✅ ठीक है, आपकी फसल/जिला सहेज लूँगा। कभी भी /profile से बदल या हटा सकते हैं।",
        "consent_declined": "👍 ठीक है, प्रोफ़ाइल में फसल/जिला नहीं सहेजूँगा। बातचीत का संदर्भ /disconnect तक रहेगा। अब सवाल पूछिए।",
        "ask_anything": (
            "अब पूछिए, जैसे:\n"
            "«मेरे पास बाराबंकी में 120 क्विंटल आलू है, आज बेचूँ या रुकूँ?»"),
        "help": (
            "*कमांड*\n"
            "/start – शुरू करें\n"
            "/help – मदद\n"
            "/profile – आपकी जानकारी देखें/बदलें\n"
            "/language – भाषा बदलें\n"
            "/myadvice – पिछली सलाह\n"
            "/mandi <फसल> – मंडी भाव\n"
            "/schemes <फसल> – सरकारी योजनाएँ\n"
            "/disconnect – सारा डेटा हटाएँ\n\n"
            "या सीधे अपना सवाल लिख दीजिए।"),
        "profile_header": "*आपकी जानकारी*",
        "p_language": "भाषा", "p_name": "नाम", "p_village": "जिला/गाँव",
        "p_crops": "फसलें", "p_qty": "मात्रा", "p_none": "—",
        "p_notify_on": "🔔 सूचनाएँ: चालू", "p_notify_off": "🔕 सूचनाएँ: बंद",
        "p_linked": "🔗 वेबसाइट खाता जुड़ा है", "p_unlinked": "वेबसाइट खाता नहीं जुड़ा",
        "btn_set_name": "नाम सेट करें", "btn_toggle_notify": "सूचनाएँ चालू/बंद",
        "btn_link": "🔗 वेबसाइट खाता जोड़ें", "btn_clear": "🗑 जानकारी हटाएँ",
        "ask_name": "अपना नाम भेजिए (या /skip):",
        "name_saved": "✅ नाम सहेजा गया।", "skipped": "ठीक है, छोड़ दिया।",
        "notify_on": "🔔 सूचनाएँ चालू — आपकी सहमति से। कभी भी बंद कर सकते हैं।",
        "notify_off": "🔕 सूचनाएँ बंद कर दी गईं।",
        "link_code": (
            "🔗 *वेबसाइट खाता जोड़ना*\n\n"
            "यह कोड वेबसाइट पर लॉगिन करके 'Telegram जोड़ें' में डालिए "
            "(15 मिनट तक मान्य, एक बार):\n\n`{code}`\n\n"
            "_हम नाम या फ़ोन से अपने-आप मिलान नहीं करते।_"),
        "link_unavailable": "वेबसाइट खाता जोड़ना अभी उपलब्ध नहीं है; सुरक्षित वेबसाइट लॉगिन तैयार होने पर चालू होगा।",
        "mandi_need_crop": "किस फसल के भाव? जैसे: /mandi आलू",
        "schemes_need_crop": "किस फसल की योजनाएँ? जैसे: /schemes धान",
        "no_advice": "अभी कोई सहेजी सलाह नहीं है। सवाल पूछिए, मैं सलाह दूँगा।",
        "myadvice_header": "*पिछली सलाह*",
        "disconnect_confirm": (
            "⚠️ इससे आपकी *सारी जानकारी और सलाह हट जाएगी* और इसे वापस नहीं लाया जा "
            "सकता। क्या पक्का हटाना है?"),
        "disconnected": "✅ आपका सारा डेटा हटा दिया गया। /start से फिर शुरू कर सकते हैं।",
        "cancelled": "ठीक है, कुछ नहीं हटाया।",
        "demo_badge": "\n\n⚠️ _डेमो डेटा — असली भाव नहीं।_",
        "unknown_cmd": "यह कमांड समझ नहीं आई। /help देखें।",
        "send_text": "कृपया टेक्स्ट में सवाल भेजिए।",
        "error": "क्षमा करें, अभी दिक़्क़त आई। थोड़ी देर बाद फिर कोशिश करें।",
        "kcc": "किसान कॉल सेंटर",
    },
    "en-IN": {
        "welcome_new": (
            "🙏 Namaste! I'm *KrishiSetu Mandi Saathi*.\n\n"
            "I tell you — *sell today or wait?* — using mandi prices, freight and "
            "the right govt scheme, for your own crop.\n\n"
            "No website account needed. First, pick your language:"),
        "welcome_back": "🙏 Welcome back! Just ask your question, or see /help.",
        "choose_language": "Choose a language:",
        "language_set": "Language set: *English*",
        "privacy": (
            "🔒 *Your privacy*\n\n"
            "To answer, I ask your crop, quantity and district — just for that "
            "question.\n\nMay I *save your crop and district* so you don't repeat "
            "them next time? This is optional — you can use everything without it.\n\n"
            "Your conversation and advice stay linked to your Telegram ID for continuity; "
            "/disconnect deletes everything.\n\n"
            "_I never ask for Aadhaar, bank passwords or OTPs._"),
        "consent_saved": "✅ Okay, I'll remember your crop/district. Change or delete anytime via /profile.",
        "consent_declined": "👍 I won't save crop/district in your profile. Conversation context stays until /disconnect. Go ahead and ask.",
        "ask_anything": "Now ask, e.g.:\n\"I have 120 quintal potato in Barabanki, sell today or wait?\"",
        "help": (
            "*Commands*\n"
            "/start – begin\n/help – help\n/profile – view/edit your info\n"
            "/language – change language\n/myadvice – past advice\n"
            "/mandi <crop> – mandi prices\n/schemes <crop> – govt schemes\n"
            "/disconnect – delete all data\n\nOr just type your question."),
        "profile_header": "*Your info*",
        "p_language": "Language", "p_name": "Name", "p_village": "District/Village",
        "p_crops": "Crops", "p_qty": "Quantity", "p_none": "—",
        "p_notify_on": "🔔 Notifications: ON", "p_notify_off": "🔕 Notifications: OFF",
        "p_linked": "🔗 Website account linked", "p_unlinked": "No website account linked",
        "btn_set_name": "Set name", "btn_toggle_notify": "Toggle notifications",
        "btn_link": "🔗 Link website account", "btn_clear": "🗑 Delete my data",
        "ask_name": "Send your name (or /skip):",
        "name_saved": "✅ Name saved.", "skipped": "Okay, skipped.",
        "notify_on": "🔔 Notifications ON — with your consent. Turn off anytime.",
        "notify_off": "🔕 Notifications turned off.",
        "link_code": (
            "🔗 *Link website account*\n\nLog in on the website and enter this code "
            "in 'Link Telegram' (valid 15 min, one-time):\n\n`{code}`\n\n"
            "_We never auto-match by name or phone._"),
        "link_unavailable": "Website account linking is not available yet. It will be enabled when secure website login is ready.",
        "mandi_need_crop": "Which crop? e.g. /mandi potato",
        "schemes_need_crop": "Which crop's schemes? e.g. /schemes paddy",
        "no_advice": "No saved advice yet. Ask a question and I'll advise.",
        "myadvice_header": "*Past advice*",
        "disconnect_confirm": (
            "⚠️ This *deletes all your info and advice* permanently. Are you sure?"),
        "disconnected": "✅ All your data was deleted. Use /start to begin again.",
        "cancelled": "Okay, nothing deleted.",
        "demo_badge": "\n\n⚠️ _Demo data — not live prices._",
        "unknown_cmd": "I didn't understand that command. See /help.",
        "send_text": "Please send your question as text.",
        "error": "Sorry, something went wrong. Please try again shortly.",
        "kcc": "Kisan Call Centre",
    },
}


def _lang(db: Session, tid) -> str:
    p = db.get(FarmerProfile, str(tid))
    return p.language_code if p and p.language_code in T else DEFAULT_LANG


def tr(db: Session, tid, key: str) -> str:
    return T[_lang(db, tid)].get(key, T[DEFAULT_LANG].get(key, key))


def _lang_keyboard() -> list[list[tuple[str, str]]]:
    return [[(label, f"lang:{code}")] for code, label in LANGUAGES.items()]


# --- top-level dispatch -----------------------------------------------------

def handle_update(db: Session, update: dict) -> list[Reply]:
    """Pure logic for one Telegram update. No network. Returns replies to send."""
    try:
        cq = update.get("callback_query")
        if cq:
            tid = cq["from"]["id"]
            return _on_callback(db, tid, cq.get("data", "") or "")
        msg = update.get("message") or update.get("edited_message")
        if not msg:
            return []
        tid = msg["from"]["id"]
        text = (msg.get("text") or "").strip()
        if not text:
            return [Reply(tr(db, tid, "send_text"))]
        if text.startswith("/"):
            return _on_command(db, tid, text)
        return _on_text(db, tid, text)
    except Exception:  # never crash the poll loop on one bad update
        log.exception("handle_update failed")
        return [Reply(T[DEFAULT_LANG]["error"])]


def _on_command(db: Session, tid, text: str) -> list[Reply]:
    parts = text[1:].split(maxsplit=1)
    cmd = parts[0].split("@")[0].lower()
    arg = parts[1].strip() if len(parts) > 1 else ""

    if cmd == "start":
        return _cmd_start(db, tid, arg)
    if cmd == "help":
        return [Reply(tr(db, tid, "help"))]
    if cmd == "language":
        return [Reply(tr(db, tid, "choose_language"), _lang_keyboard())]
    if cmd == "profile":
        return _cmd_profile(db, tid)
    if cmd == "myadvice":
        return _cmd_myadvice(db, tid)
    if cmd == "mandi":
        return _cmd_mandi(db, tid, arg)
    if cmd == "schemes":
        return _cmd_schemes(db, tid, arg)
    if cmd == "link":
        return _cmd_link(db, tid)
    if cmd == "disconnect":
        return [Reply(tr(db, tid, "disconnect_confirm"),
                      [[("✅", "disc:yes"), ("❌", "disc:no")]])]
    if cmd == "skip":
        p = farmer.get_or_create(db, tid)
        if p.ui_state:
            p.ui_state = None
            db.commit()
        return [Reply(tr(db, tid, "skipped"))]
    return [Reply(tr(db, tid, "unknown_cmd"))]


def _cmd_start(db: Session, tid, payload: str = "") -> list[Reply]:
    if payload.startswith("link_"):
        status = farmer.consume_website_start_link(db, payload[5:], tid)
        if status == "linked":
            return [Reply("✅ वेबसाइट खाता इस Telegram प्रोफ़ाइल से सुरक्षित रूप से जुड़ गया।")]
        if status == "already_linked":
            return [Reply("यह Telegram प्रोफ़ाइल पहले से दूसरे वेबसाइट खाते से जुड़ी है। मदद के लिए /help देखें।")]
        return [Reply("यह जोड़ने वाला लिंक गलत या समय-सीमा से बाहर है। वेबसाइट पर फिर से कोशिश करें।")]
    existed = db.get(FarmerProfile, str(tid)) is not None
    p = farmer.get_or_create(db, tid)
    db.commit()
    if not existed:
        return [Reply(tr(db, tid, "welcome_new"), _lang_keyboard())]
    if p.ui_state == "await_consent":
        return [Reply(tr(db, tid, "privacy"), _consent_kb())]
    return [Reply(tr(db, tid, "welcome_back"))]


def _consent_kb() -> list[list[tuple[str, str]]]:
    return [[("✅ सहेजें / Save", "consent:yes"),
             ("बिना सहेजे / No", "consent:no")]]


def _on_callback(db: Session, tid, data: str) -> list[Reply]:
    if data.startswith("lang:"):
        code = data.split(":", 1)[1]
        if code not in LANGUAGES:
            code = DEFAULT_LANG
        farmer.set_language(db, tid, code)
        p = farmer.get_or_create(db, tid)
        p.ui_state = "await_consent"
        db.commit()
        return [Reply(tr(db, tid, "language_set")),
                Reply(tr(db, tid, "privacy"), _consent_kb())]
    if data.startswith("consent:"):
        yes = data.endswith(":yes")
        farmer.set_consent(db, tid, store=yes)
        p = farmer.get_or_create(db, tid)
        p.ui_state = None
        db.commit()
        key = "consent_saved" if yes else "consent_declined"
        return [Reply(tr(db, tid, key)), Reply(tr(db, tid, "ask_anything"))]
    if data == "disc:yes":
        farmer.delete_all_data(db, tid)
        return [Reply(T[DEFAULT_LANG]["disconnected"])]
    if data == "disc:no":
        return [Reply(tr(db, tid, "cancelled"))]
    if data == "profile:name":
        p = farmer.get_or_create(db, tid)
        if not p.consent_store:
            return [Reply(tr(db, tid, "consent_declined"))]
        p.ui_state = "await_name"
        db.commit()
        return [Reply(tr(db, tid, "ask_name"))]
    if data == "profile:notify":
        p = farmer.get_or_create(db, tid)
        farmer.set_consent(db, tid, notify=not p.consent_notify)
        p2 = farmer.get_or_create(db, tid)
        return [Reply(tr(db, tid, "notify_on" if p2.consent_notify else "notify_off"))]
    if data == "profile:link":
        return _cmd_link(db, tid)
    if data == "profile:clear":
        return [Reply(tr(db, tid, "disconnect_confirm"),
                      [[("✅", "disc:yes"), ("❌", "disc:no")]])]
    return [Reply(tr(db, tid, "unknown_cmd"))]


def _on_text(db: Session, tid, text: str) -> list[Reply]:
    p = farmer.get_or_create(db, tid)
    # Explicit profile edit in progress?
    if p.ui_state == "await_name":
        p.name = text[:80]
        p.ui_state = None
        db.commit()
        return [Reply(tr(db, tid, "name_saved"))]

    farmer.seed_session_from_profile(db, tid)
    sid = farmer.session_id_for(tid)

    # Brain: OpenAI orchestrator (any language, real numbers via tools) when
    # available and it succeeds; otherwise the deterministic engine.
    if openai_llm.available():
        facts = {k: v for k, v in {"village": p.village, "crops": p.crops,
                                   "name": p.name}.items() if v}
        conv = openai_llm.converse(db, text, history=_HISTORY.get(str(tid)),
                                   known_facts=facts or None)
        if conv.get("provider") == "openai" and conv.get("reply"):
            _HISTORY[str(tid)] = conv.get("messages", [])
            card = conv.get("card")
            reply = conv["reply"]
            if card:
                _persist_from_result(db, tid, {"intent": {
                    "village": card.get("village"), "crop": card.get("crop")}})
                _save_advice(db, sid, {"card": card, "reply": reply})
                if card.get("is_demo_data"):
                    reply = reply + tr(db, tid, "demo_badge")
            return [Reply(reply)]

    # Deterministic fallback (shared sell/hold/split engine).
    result = conversation.handle_message(
        db, text=text, session_id=sid, language_code=p.language_code)
    reply = result.get("reply", "") or tr(db, tid, "error")
    if result.get("status") == "ok":
        _persist_from_result(db, tid, result)
        _save_advice(db, sid, result)
        if result.get("is_demo_data"):
            reply = reply + tr(db, tid, "demo_badge")
    return [Reply(reply)]


def _persist_from_result(db: Session, tid, result: dict) -> None:
    """Save learned crop/district to the profile — only with consent."""
    p = db.get(FarmerProfile, str(tid))
    if not p or not p.consent_store:
        return
    intent = result.get("intent") or {}
    changed = False
    if intent.get("village") and p.village != intent["village"]:
        p.village = intent["village"]; changed = True
    crop = intent.get("crop")
    if crop and crop not in (p.crops or []):
        p.crops = list(p.crops or []) + [crop]; changed = True
    if changed:
        db.commit()


def _save_advice(db: Session, sid: str, result: dict) -> None:
    card = result.get("card") or {}
    if not card:
        return
    row = SavedAdvice(
        session_id=sid, phone=None,
        crop=card.get("crop", "?"), verdict=card.get("verdict", "?"),
        card=card, spoken_text=result.get("reply", ""),
    )
    db.add(row)
    db.commit()


def _cmd_profile(db: Session, tid) -> list[Reply]:
    p = farmer.get_or_create(db, tid)
    L = T[_lang(db, tid)]
    none = L["p_none"]
    lines = [
        L["profile_header"],
        f"{L['p_language']}: {LANGUAGES.get(p.language_code, p.language_code)}",
        f"{L['p_name']}: {p.name or none}",
        f"{L['p_village']}: {p.village or none}",
        f"{L['p_crops']}: {', '.join(p.crops) if p.crops else none}",
        L["p_notify_on"] if p.consent_notify else L["p_notify_off"],
        L["p_linked"] if p.linked_user_id else L["p_unlinked"],
    ]
    kb = [
        ([(L["btn_set_name"], "profile:name")] if p.consent_store else [])
        + [(L["btn_toggle_notify"], "profile:notify")],
        [(L["btn_link"], "profile:link")],
        [(L["btn_clear"], "profile:clear")],
    ]
    return [Reply("\n".join(lines), kb)]


def _cmd_myadvice(db: Session, tid) -> list[Reply]:
    sid = farmer.session_id_for(tid)
    rows = db.execute(
        select(SavedAdvice).where(SavedAdvice.session_id == sid)
        .order_by(SavedAdvice.created_at.desc()).limit(10)
    ).scalars().all()
    if not rows:
        return [Reply(tr(db, tid, "no_advice"))]
    L = T[_lang(db, tid)]
    lines = [L["myadvice_header"]]
    for r in rows:
        lines.append(f"• {r.created_at:%Y-%m-%d} — {r.crop}: *{r.verdict}*")
    return [Reply("\n".join(lines))]


def _cmd_mandi(db: Session, tid, arg: str) -> list[Reply]:
    p = farmer.get_or_create(db, tid)
    crop_text = arg or (p.crops[0] if p.crops else "")
    if not crop_text:
        return [Reply(tr(db, tid, "mandi_need_crop"))]
    c = resolve_crop(crop_text)
    if not c:
        return [Reply(tr(db, tid, "mandi_need_crop"))]
    village = p.village or ""
    quotes, source = nearby_quotes(c["key"], village, limit=3)
    s = get_settings()
    costs = CostAssumptions(
        freight_rate_per_q_per_km=s.freight_rate_per_q_per_km,
        mandi_charge_pct=s.mandi_charge_pct, risk_buffer_per_q=s.risk_buffer_per_q)
    L = T[_lang(db, tid)]
    head = f"*{c['hi']}* — {L['p_village']}: {village or L['p_none']}"
    lines = [head]
    for q in quotes:
        net = compute_mandi_net(q, 1.0, costs)
        dist = f"{q.distance_km:.0f} km" if q.distance_km is not None else "?"
        lines.append(f"• {q.name}: ₹{q.modal_price}/q · नेट ₹{net.net_per_q:.0f}/q · {dist}")
    if source == "sample-demo":
        lines.append(tr(db, tid, "demo_badge").strip())
    return [Reply("\n".join(lines))]


def _cmd_schemes(db: Session, tid, arg: str) -> list[Reply]:
    p = farmer.get_or_create(db, tid)
    crop_text = arg or (p.crops[0] if p.crops else "")
    if not crop_text:
        return [Reply(tr(db, tid, "schemes_need_crop"))]
    c = resolve_crop(crop_text)
    key = c["key"] if c else crop_text
    res = scheme.schemes_for(key, district=p.village or None)
    L = T[_lang(db, tid)]
    if not res["schemes"]:
        note = res.get("note") or ""
        return [Reply(f"{note}\n{L['kcc']}: {res['kisan_call_centre']}")]
    lines = []
    for sc in res["schemes"][:4]:
        lines.append(
            f"*{sc['name']}*\n{sc.get('benefit', '')}\n"
            f"_{sc.get('verification_status', '')}_ · {sc.get('official_source', '')}")
    lines.append(f"{L['kcc']}: {res['kisan_call_centre']}")
    return [Reply("\n\n".join(lines))]


def _cmd_link(db: Session, tid) -> list[Reply]:
    if not get_settings().website_link_signing_key:
        return [Reply(tr(db, tid, "link_unavailable"))]
    code = farmer.start_link(db, tid)
    return [Reply(tr(db, tid, "link_code").format(code=code))]


# --- transport (long-poll getUpdates) --------------------------------------

def _api(method: str) -> str:
    s = get_settings()
    return f"{s.telegram_api_base}/bot{s.telegram_bot_token}/{method}"


def _markup(reply: Reply) -> dict | None:
    if not reply.keyboard:
        return None
    return {"inline_keyboard": [
        [{"text": lbl, "callback_data": data} for (lbl, data) in row]
        for row in reply.keyboard
    ]}


def run() -> None:  # pragma: no cover - network loop
    import httpx

    s = get_settings()
    if not s.telegram_enabled:
        raise SystemExit(
            "TELEGRAM_BOT_TOKEN is not set. Create a bot with @BotFather, put the "
            "token in backend/.env (TELEGRAM_BOT_TOKEN=...), then rerun.")

    log.info("Telegram bot starting (long-poll). Ctrl-C to stop.")
    offset = 0
    with httpx.Client(timeout=60) as client:
        # Clear any stale webhook so getUpdates works.
        try:
            client.post(_api("deleteWebhook"), json={"drop_pending_updates": False})
        except Exception:
            pass
        # Register the farmer command menu (the "/" button in Telegram).
        try:
            me = client.get(_api("getMe")).json().get("result", {})
            log.info("Connected as @%s", me.get("username", "?"))
            client.post(_api("setMyCommands"), json={"commands": [
                {"command": c, "description": d} for c, d in COMMAND_MENU]})
        except Exception as e:
            log.warning("startup setup failed: %s", e)
        while True:
            try:
                r = client.get(_api("getUpdates"),
                               params={"offset": offset, "timeout": 50})
                updates = r.json().get("result", [])
            except Exception as e:
                log.warning("getUpdates failed: %s", e)
                continue
            for up in updates:
                offset = up["update_id"] + 1
                db = SessionLocal()
                try:
                    replies = handle_update(db, up)
                finally:
                    db.close()
                chat_id = _chat_id(up)
                cq_id = (up.get("callback_query") or {}).get("id")
                if cq_id:
                    _safe(client, "answerCallbackQuery", {"callback_query_id": cq_id})
                for rep in replies:
                    if not chat_id:
                        continue
                    payload = {"chat_id": chat_id, "text": rep.text,
                               "parse_mode": "Markdown"}
                    mk = _markup(rep)
                    if mk:
                        payload["reply_markup"] = mk
                    _safe(client, "sendMessage", payload)


def _chat_id(update: dict):  # pragma: no cover
    msg = (update.get("message") or update.get("edited_message")
           or (update.get("callback_query") or {}).get("message"))
    return (msg or {}).get("chat", {}).get("id")


def _safe(client, method: str, payload: dict) -> None:  # pragma: no cover
    try:
        client.post(_api(method), json=payload)
    except Exception as e:
        log.warning("%s failed: %s", method, e)
