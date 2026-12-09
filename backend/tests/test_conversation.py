"""Integration tests for the shared conversation path (web + voice + IVR use it).
Covers the acceptance scenario and the one-question-at-a-time missing-field flow.
"""
import pytest

from app.database import SessionLocal, init_db
from app.services import conversation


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


def test_acceptance_hindi_extraction_and_verdict(db):
    text = "मेरे पास बाराबंकी में 120 क्विंटल आलू है, कोल्ड स्टोर में रखा है। क्या आज बेच दूँ या रुकूँ?"
    r = conversation.handle_message(db, text=text, session_id=None)
    assert r["status"] == "ok"
    i = r["intent"]
    assert i["crop"] == "potato"
    assert i["quantity_quintal"] == 120.0
    assert i["village"] == "Barabanki"
    assert i["storage"] == "cold_store"
    card = r["card"]
    assert card["verdict"] in ("SELL", "HOLD", "SPLIT", "INSUFFICIENT_DATA")
    assert card["best_mandi"]
    assert card["net_per_quintal"] is not None
    assert card["data_source"] in ("agmarknet-live", "sample-demo", "agmarknet-unavailable", "not-configured")
    # The spoken reply must be non-empty Hindi phrasing.
    assert r["reply"] and len(r["reply"]) > 10


def test_missing_fields_asked_one_at_a_time(db):
    r1 = conversation.handle_message(db, text="गेहूँ बेचना है", session_id=None)
    assert r1["status"] == "need_more"
    assert r1["ask_field"] == "quantity"
    sid = r1["session_id"]

    r2 = conversation.handle_message(db, text="50 क्विंटल", session_id=sid)
    assert r2["status"] == "need_more"
    assert r2["ask_field"] == "village"

    r3 = conversation.handle_message(db, text="हरदोई", session_id=sid)
    assert r3["status"] == "ok"
    assert r3["card"]["crop"] == "wheat"
    assert r3["card"]["quantity_quintal"] == 50.0


def test_context_is_preserved_across_turns(db):
    r1 = conversation.handle_message(db, text="आलू", session_id=None)
    sid = r1["session_id"]
    conversation.handle_message(db, text="80 क्विंटल", session_id=sid)
    r3 = conversation.handle_message(db, text="Lucknow", session_id=sid)
    # Crop from turn 1 and quantity from turn 2 must survive to turn 3.
    assert r3["status"] == "ok"
    assert r3["intent"]["crop"] == "potato"
    assert r3["intent"]["quantity_quintal"] == 80.0
