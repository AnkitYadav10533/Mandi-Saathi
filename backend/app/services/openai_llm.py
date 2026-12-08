"""OpenAI reasoning/orchestration brain.

The farmer may speak/type in ANY language. The LLM runs the conversation and
decides what to look up, but it gets EVERY number — prices, net-in-hand,
forecast, the sell/hold/split verdict, scheme benefits — from the deterministic
backend via tool calls. It is explicitly forbidden to invent or estimate a
figure. Sarvam stays STT/TTS; this module is only the "brain".

When OPENAI_API_KEY is unset (or the `openai` package is missing), `available()`
is False and callers fall back to the deterministic `conversation` engine, so
the app still runs free with no OpenAI key.

The tools are the SAME services the website/IVR use — no duplicated maths:
  get_advisory   -> advisory.build_advisory  (verdict + nets + forecast + schemes)
  get_mandi_prices -> mandi_data.nearby_quotes + recommendation.compute_mandi_net
  get_schemes    -> scheme.schemes_for
"""
from __future__ import annotations

import json
import logging

from sqlalchemy.orm import Session

from ..config import get_settings
from . import advisory, scheme
from .intent import Intent
from .mandi_data import nearby_quotes, resolve_crop
from .recommendation import CostAssumptions, compute_mandi_net

log = logging.getLogger("mandi_saathi.openai")

MODEL_FALLBACK = "gpt-4o-mini"
MAX_TOOL_ROUNDS = 5

SYSTEM_PROMPT = (
    "You are KrishiSetu Mandi Saathi, a warm, practical advisor for Indian "
    "farmers deciding whether to sell a crop today or wait.\n"
    "LANGUAGE: Reply in the SAME language and script the farmer used — Hindi, "
    "English, or a Hindi dialect like Bhojpuri/Awadhi. Keep it short and "
    "spoken-friendly (under 90 words), no markdown.\n"
    "HARD RULES — honesty:\n"
    "- You must NOT invent, estimate, round differently, or guess ANY number: "
    "no price, net amount, forecast, percentage, date, or scheme benefit. Every "
    "figure you state must come from a tool result in this conversation.\n"
    "- To give a sell/hold/split decision you MUST call get_advisory; never "
    "decide it yourself. The backend computes the verdict.\n"
    "- For a price question call get_mandi_prices; for schemes call get_schemes.\n"
    "- If you are missing the crop, quantity (in quintals), or district/village, "
    "ask the farmer for just the missing one. If a tool returns no data or "
    "status need_more/insufficient, say so plainly and, when unsure, give the "
    "Kisan Call Centre number 1800-180-1551. Do not fabricate a reassuring "
    "answer.\n"
    "- Mention when data is sample/demo if a tool says so (is_demo_data)."
)

TOOLS = [
    {"type": "function", "function": {
        "name": "get_advisory",
        "description": ("Compute the full sell/hold/split recommendation for a "
                        "crop: verdict, net-in-hand per quintal, 3 best mandis, "
                        "7-day price forecast band, and matching schemes. Call "
                        "this for any 'should I sell or wait' question."),
        "parameters": {"type": "object", "properties": {
            "crop": {"type": "string", "description": "crop name in any language, e.g. potato/आलू"},
            "quantity_quintal": {"type": "number", "description": "quantity in quintals"},
            "village": {"type": "string", "description": "farmer's district or village"},
            "storage": {"type": "string", "enum": ["cold_store", "home", "none"]},
            "ability_to_wait": {"type": "boolean"},
        }, "required": ["crop", "quantity_quintal", "village"]}}},
    {"type": "function", "function": {
        "name": "get_mandi_prices",
        "description": "Top nearby mandis for a crop with modal price and net-in-hand after freight+charges.",
        "parameters": {"type": "object", "properties": {
            "crop": {"type": "string"},
            "village": {"type": "string"},
            "quantity_quintal": {"type": "number"},
        }, "required": ["crop"]}}},
    {"type": "function", "function": {
        "name": "get_schemes",
        "description": "Government schemes matching a crop (and optionally district), each with its official source and verification status.",
        "parameters": {"type": "object", "properties": {
            "crop": {"type": "string"},
            "district": {"type": "string"},
        }, "required": ["crop"]}}},
]


def available() -> bool:
    if not get_settings().openai_enabled:
        return False
    try:
        import openai  # noqa: F401
    except Exception:
        return False
    return True


def _client():
    from openai import OpenAI
    return OpenAI(api_key=get_settings().openai_api_key)


# --- tool implementations (the real, deterministic backend) -----------------

def _costs() -> CostAssumptions:
    s = get_settings()
    return CostAssumptions(
        freight_rate_per_q_per_km=s.freight_rate_per_q_per_km,
        mandi_charge_pct=s.mandi_charge_pct, risk_buffer_per_q=s.risk_buffer_per_q)


def dispatch_tool(name: str, args: dict) -> dict:
    """Run a tool against the real services. Returns a JSON-able dict.

    No LLM here — this is where the honest numbers come from.
    """
    if name == "get_advisory":
        intent = Intent(
            crop=args.get("crop"),
            quantity_quintal=_num(args.get("quantity_quintal")),
            village=args.get("village"),
            storage=args.get("storage") if args.get("storage") in (
                "cold_store", "home", "none") else None,
            ability_to_wait=args.get("ability_to_wait"),
            intent="sell_or_hold",
        )
        res = advisory.build_advisory(intent, phrase_with_llm=False)
        if res.get("status") != "ok":
            return {"status": res.get("status", "need_more"),
                    "missing": res.get("missing", [])}
        return {"status": "ok", "is_demo_data": res["is_demo_data"],
                "data_source": res["data_source"], **res["card"]}

    if name == "get_mandi_prices":
        c = resolve_crop(args.get("crop", ""))
        if not c:
            return {"status": "unknown_crop", "crop": args.get("crop")}
        qty = _num(args.get("quantity_quintal")) or 1.0
        quotes, source = nearby_quotes(c["key"], args.get("village", "") or "", limit=3)
        costs = _costs()
        rows = []
        for q in quotes:
            net = compute_mandi_net(q, qty, costs)
            rows.append({"mandi": q.name, "district": q.district,
                         "modal_price": q.modal_price, "price_date": q.price_date,
                         "distance_km": q.distance_km,
                         "net_per_quintal": round(net.net_per_q, 2)})
        return {"status": "ok", "crop": c["key"], "crop_label": c["hi"],
                "is_demo_data": source == "sample-demo", "quotes": rows}

    if name == "get_schemes":
        c = resolve_crop(args.get("crop", ""))
        key = c["key"] if c else args.get("crop", "")
        res = scheme.schemes_for(key, district=args.get("district"))
        return {"crop": key, "schemes": [
            {"name": s["name"], "benefit": s.get("benefit"),
             "eligibility": s.get("eligibility"),
             "verification_status": s.get("verification_status"),
             "official_source": s.get("official_source"),
             "deadline": s.get("deadline")} for s in res["schemes"]],
            "kisan_call_centre": res["kisan_call_centre"], "note": res.get("note")}

    return {"error": f"unknown tool {name}"}


def _num(v):
    try:
        return float(v) if v is not None else None
    except (TypeError, ValueError):
        return None


# --- the conversation loop --------------------------------------------------

def converse(db: Session, user_text: str, *, history: list[dict] | None = None,
             known_facts: dict | None = None) -> dict:
    """Run one farmer turn through the OpenAI brain with real-data tools.

    Returns {"provider": "openai"|"unavailable"|"error", "reply": str|None,
             "card": dict|None, "messages": [...updated history...]}.
    `history` is prior [{role, content}] turns (the caller persists them).
    """
    if not available():
        return {"provider": "unavailable", "reply": None, "card": None}

    system = SYSTEM_PROMPT
    if known_facts:
        system += "\nKnown about this farmer (use if relevant): " + json.dumps(
            known_facts, ensure_ascii=False)
    messages = [{"role": "system", "content": system}]
    messages += list(history or [])
    messages.append({"role": "user", "content": user_text})

    model = get_settings().openai_model or MODEL_FALLBACK
    card = None
    try:
        client = _client()
        for _ in range(MAX_TOOL_ROUNDS):
            resp = client.chat.completions.create(
                model=model, messages=messages, tools=TOOLS,
                tool_choice="auto", temperature=0.2)
            msg = resp.choices[0].message
            if not msg.tool_calls:
                reply = (msg.content or "").strip()
                messages.append({"role": "assistant", "content": reply})
                return {"provider": "openai", "reply": reply, "card": card,
                        "messages": _history_tail(messages)}
            # Echo the assistant tool-call turn, then answer each tool.
            messages.append({
                "role": "assistant", "content": msg.content or "",
                "tool_calls": [{
                    "id": tc.id, "type": "function",
                    "function": {"name": tc.function.name,
                                 "arguments": tc.function.arguments}}
                    for tc in msg.tool_calls]})
            for tc in msg.tool_calls:
                try:
                    args = json.loads(tc.function.arguments or "{}")
                except json.JSONDecodeError:
                    args = {}
                result = dispatch_tool(tc.function.name, args)
                if tc.function.name == "get_advisory" and result.get("status") == "ok":
                    card = result
                messages.append({"role": "tool", "tool_call_id": tc.id,
                                 "content": json.dumps(result, ensure_ascii=False,
                                                       default=str)})
        # Ran out of rounds without a plain reply.
        return {"provider": "error", "reply": None, "card": card,
                "error": "max tool rounds"}
    except Exception as e:  # never fake a success
        log.warning("OpenAI converse failed: %s", e)
        return {"provider": "error", "reply": None, "card": card, "error": str(e)}


def _history_tail(messages: list[dict], keep: int = 8) -> list[dict]:
    """Keep the recent user/assistant text turns for the next call (drop system,
    tool scaffolding, and tool_call echoes to stay small and valid)."""
    turns = [m for m in messages
             if m["role"] in ("user", "assistant") and m.get("content")
             and not m.get("tool_calls")]
    return turns[-keep:]
