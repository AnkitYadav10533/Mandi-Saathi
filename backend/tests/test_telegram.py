"""Acceptance tests for the Telegram farmer channel (sections 1-7 of the spec).

Exercise the pure `handle_update` logic + farmer service directly — no bot token
or network needed. Each test uses a distinct Telegram id so it is independent of
the shared demo DB.
"""
import pytest
import base64
import hashlib
import hmac
import json
import time

from app.database import SessionLocal, init_db
from app.models import ConversationSession, FarmerProfile, SavedAdvice
from app.services import farmer, telegram
from app.routers import telegram as telegram_router
from pydantic import ValidationError

ACCEPT_HI = ("मेरे पास बाराबंकी में 120 क्विंटल आलू है, कोल्ड स्टोर में रखा है। "
             "क्या आज बेच दूँ या रुकूँ?")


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


@pytest.fixture(autouse=True)
def _no_openai(monkeypatch):
    # Exercise the deterministic fallback path (no network/credits in tests).
    monkeypatch.setattr(telegram.openai_llm, "available", lambda: False)


@pytest.fixture(autouse=True)
def _clean():
    # Tests share the demo SQLite DB; start each from a clean slate for its ids.
    s = SessionLocal()
    try:
        for t in range(900100, 900120):
            farmer.delete_all_data(s, t)
    finally:
        s.close()
    yield


def _msg(tid, text):
    return {"update_id": 1,
            "message": {"from": {"id": tid}, "chat": {"id": tid}, "text": text}}


def _cb(tid, data):
    return {"update_id": 1, "callback_query": {
        "id": "c", "from": {"id": tid},
        "message": {"chat": {"id": tid}}, "data": data}}


def test_1_new_user_start_begins_immediately(db):
    tid = 900101
    replies = telegram.handle_update(db, _msg(tid, "/start"))
    assert replies and replies[0].keyboard  # language choice offered
    # A profile exists right away — no website step.
    assert db.get(FarmerProfile, str(tid)) is not None


def test_2_no_website_account_required(db):
    tid = 900102
    telegram.handle_update(db, _msg(tid, "/start"))
    out = telegram.handle_update(db, _msg(tid, ACCEPT_HI))
    assert out and ("बेच" in out[0].text or "रुक" in out[0].text or len(out[0].text) > 10)
    p = db.get(FarmerProfile, str(tid))
    assert p.linked_user_id is None  # worked with no website account


def test_3_returning_user_keeps_context(db):
    tid = 900103
    telegram.handle_update(db, _msg(tid, "/start"))
    telegram.handle_update(db, _msg(tid, "आलू"))
    telegram.handle_update(db, _msg(tid, "80 क्विंटल"))
    out = telegram.handle_update(db, _msg(tid, "Lucknow"))
    text = out[0].text
    # crop from turn 1 + qty from turn 2 survived into the final advisory.
    assert "आलू" in text or "SELL" in text or "HOLD" in text or "SPLIT" in text
    sess = db.get(ConversationSession, farmer.session_id_for(tid))
    assert sess.intent["crop"] == "potato"
    assert sess.intent["quantity_quintal"] == 80.0


def test_4_language_preference_persists(db):
    tid = 900104
    telegram.handle_update(db, _msg(tid, "/start"))
    telegram.handle_update(db, _cb(tid, "lang:en-IN"))
    assert db.get(FarmerProfile, str(tid)).language_code == "en-IN"
    # /help now comes back in English.
    out = telegram.handle_update(db, _msg(tid, "/help"))
    assert "Commands" in out[0].text


def test_5_mandi_uses_data_integration(db):
    tid = 900105
    telegram.handle_update(db, _msg(tid, "/start"))
    out = telegram.handle_update(db, _msg(tid, "/mandi आलू"))
    text = out[0].text
    assert "₹" in text and "/q" in text  # real price rows from mandi_data


def test_6_verdict_uses_deterministic_engine(db):
    tid = 900106
    telegram.handle_update(db, _msg(tid, "/start"))
    telegram.handle_update(db, _msg(tid, ACCEPT_HI))
    rows = db.query(SavedAdvice).filter(
        SavedAdvice.session_id == farmer.session_id_for(tid)).all()
    assert rows, "a completed advisory should be saved to history"
    assert rows[-1].verdict in ("SELL", "HOLD", "SPLIT", "INSUFFICIENT_DATA")


def test_7_secure_website_linking(db, monkeypatch):
    tid = 900107
    monkeypatch.setattr(telegram, "get_settings", lambda: type(
        "Settings", (), {"website_link_signing_key": "unit-test-secret"})())
    telegram.handle_update(db, _msg(tid, "/start"))
    out = telegram.handle_update(db, _msg(tid, "/link"))
    # pull the code out of the message
    code = out[0].text.split("`")[1]
    res = farmer.confirm_link(db, code, website_user_id="web-user-42")
    assert res["status"] == "linked"
    assert db.get(FarmerProfile, str(tid)).linked_user_id == "web-user-42"
    # single-use: a second confirm fails.
    assert farmer.confirm_link(db, code, "web-user-42")["status"] == "used"


def test_7b_link_never_automatches_bad_token(db):
    assert farmer.confirm_link(db, "ZZZZZZZZ", "web-user-1")["status"] == "invalid"


def test_link_endpoint_requires_signed_explicit_consent(db, monkeypatch):
    tid = 900110
    code = farmer.start_link(db, tid)
    with pytest.raises(ValidationError):
        telegram_router.LinkConfirmRequest(token=code, website_user_id="attacker")

    monkeypatch.setattr(telegram_router, "get_settings", lambda: type(
        "Settings", (), {"website_link_signing_key": "unit-test-secret"})())
    claims = {"sub": "web-user-42", "aud": "krishisetu-telegram-link",
              "consent": True, "telegram_token": code, "exp": int(time.time()) + 120}
    enc = lambda value: base64.urlsafe_b64encode(value).decode().rstrip("=")
    body = enc(json.dumps(claims).encode())
    signed = f"e30.{body}"
    sig = enc(hmac.new(b"unit-test-secret", signed.encode(), hashlib.sha256).digest())
    req = telegram_router.LinkConfirmRequest(token=code, website_assertion=f"{signed}.{sig}")
    result = telegram_router.link_confirm(req, db)
    assert result["status"] == "linked"
    assert db.get(FarmerProfile, str(tid)).linked_user_id == "web-user-42"


def test_8_disconnect_deletes_all_data(db):
    tid = 900108
    telegram.handle_update(db, _msg(tid, "/start"))
    telegram.handle_update(db, _msg(tid, ACCEPT_HI))  # creates profile+session+advice
    telegram.handle_update(db, _cb(tid, "disc:yes"))
    assert db.get(FarmerProfile, str(tid)) is None
    rows = db.query(SavedAdvice).filter(
        SavedAdvice.session_id == farmer.session_id_for(tid)).all()
    assert rows == []


def test_consent_gates_profile_persistence(db):
    tid = 900109
    telegram.handle_update(db, _msg(tid, "/start"))
    telegram.handle_update(db, _cb(tid, "lang:hi-IN"))
    telegram.handle_update(db, _cb(tid, "consent:no"))   # declined storing
    telegram.handle_update(db, _msg(tid, ACCEPT_HI))
    p = db.get(FarmerProfile, str(tid))
    assert p.consent_store is False
    assert p.village is None and not p.crops  # nothing persisted without consent
