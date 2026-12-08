"""The OpenAI brain: tools must return REAL backend numbers, and the converse
loop must use those tools (never invent figures). No live OpenAI calls here —
`dispatch_tool` hits the real services directly, and the converse loop is driven
by a fake client so the honesty contract is tested without credits/network.
"""
import json

import pytest

from app.database import SessionLocal, init_db
from app.services import openai_llm

VERDICTS = ("SELL", "HOLD", "SPLIT", "INSUFFICIENT_DATA")


@pytest.fixture(scope="module", autouse=True)
def _db():
    init_db()


@pytest.fixture
def db():
    s = SessionLocal()
    try:
        yield s
    finally:
        s.close()


# --- tools return real, deterministic numbers (no LLM) ----------------------

def test_dispatch_advisory_returns_real_verdict():
    r = openai_llm.dispatch_tool("get_advisory", {
        "crop": "potato", "quantity_quintal": 120, "village": "Barabanki",
        "storage": "cold_store"})
    assert r["status"] == "ok"
    assert r["verdict"] in VERDICTS
    assert r["net_per_quintal"] is not None
    assert r["crop"] == "potato"


def test_dispatch_advisory_need_more_when_incomplete():
    r = openai_llm.dispatch_tool("get_advisory", {
        "crop": "potato", "quantity_quintal": None, "village": None})
    assert r["status"] == "need_more"
    assert "quantity" in r["missing"] and "village" in r["missing"]


def test_dispatch_mandi_prices_real_quotes():
    r = openai_llm.dispatch_tool("get_mandi_prices", {
        "crop": "आलू", "village": "Barabanki", "quantity_quintal": 50})
    assert r["status"] == "ok" and r["quotes"]
    assert all("net_per_quintal" in q for q in r["quotes"])


def test_dispatch_schemes():
    r = openai_llm.dispatch_tool("get_schemes", {"crop": "paddy"})
    assert "kisan_call_centre" in r
    assert isinstance(r["schemes"], list)


# --- converse loop uses the tool for numbers (fake client, no network) ------

class _Fn:
    def __init__(self, name, args): self.name, self.arguments = name, args


class _TC:
    def __init__(self, id, name, args):
        self.id, self.type, self.function = id, "function", _Fn(name, args)


class _Msg:
    def __init__(self, content=None, tool_calls=None):
        self.content, self.tool_calls = content, tool_calls


class _Resp:
    def __init__(self, msg): self.choices = [type("C", (), {"message": msg})()]


class _Completions:
    def __init__(self, script): self.script, self.n = script, 0

    def create(self, **kw):
        r = self.script[self.n]; self.n += 1
        return _Resp(r)


class _FakeClient:
    def __init__(self, script):
        self.chat = type("Chat", (), {"completions": _Completions(script)})()


def test_converse_uses_tool_not_invention(db, monkeypatch):
    # Round 1: model asks for get_advisory. Round 2: model gives the final reply.
    script = [
        _Msg(content="", tool_calls=[_TC(
            "call1", "get_advisory",
            json.dumps({"crop": "potato", "quantity_quintal": 120,
                        "village": "Barabanki", "storage": "cold_store"}))]),
        _Msg(content="आज बाराबंकी मंडी में बेच देना ठीक रहेगा।"),
    ]
    monkeypatch.setattr(openai_llm, "available", lambda: True)
    monkeypatch.setattr(openai_llm, "_client", lambda: _FakeClient(script))

    r = openai_llm.converse(db, "120 क्विंटल आलू बाराबंकी, बेचूँ या रुकूँ?")
    assert r["provider"] == "openai"
    assert r["reply"].startswith("आज")
    # The verdict/numbers came from the real tool, not the model.
    assert r["card"] and r["card"]["verdict"] in VERDICTS
    assert r["card"]["net_per_quintal"] is not None


def test_converse_unavailable_without_key(db, monkeypatch):
    monkeypatch.setattr(openai_llm, "available", lambda: False)
    r = openai_llm.converse(db, "hello")
    assert r["provider"] == "unavailable" and r["reply"] is None
