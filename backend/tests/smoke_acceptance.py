"""Manual smoke test of the acceptance scenario via the shared conversation path.
Run:  python tests/smoke_acceptance.py   (from backend/, venv active)
"""
import json

from app.database import SessionLocal, init_db
from app.services import conversation

init_db()
db = SessionLocal()

ACCEPTANCE = "मेरे पास बाराबंकी में 120 क्विंटल आलू है, कोल्ड स्टोर में रखा है। क्या आज बेच दूँ या रुकूँ?"

print("=== Acceptance input ===")
print(ACCEPTANCE)
res = conversation.handle_message(db, text=ACCEPTANCE, session_id=None)
print("\n=== Extracted intent ===")
print(json.dumps(res["intent"], ensure_ascii=False, indent=2))
print("\n=== Status:", res["status"], "===")
print("\n=== Spoken reply ===")
print(res["reply"])
if res.get("card"):
    c = res["card"]
    print("\n=== Advisory card ===")
    print("verdict:", c["verdict"], "| confidence:", c["confidence"],
          "| data:", c["data_source"])
    print("best mandi:", c["best_mandi"], "modal:", c["modal_price"],
          "net/q:", c["net_per_quintal"])
    print("sell:", c["sell_quantity_quintal"], "hold:", c["hold_quantity_quintal"])
    print("forecast:", c["forecast"] and {k: c["forecast"][k] for k in ("p10","p50","p90","method","history_days_available")})
    print("mandis compared:", [m["mandi"] for m in c["mandi_comparison"]])
    print("schemes:", [s["name_en"] for s in c["schemes"]["schemes"]])
    print("limitations:", c["limitations"])

# Multi-turn: missing-field flow
print("\n\n=== Multi-turn (missing fields) ===")
r1 = conversation.handle_message(db, text="गेहूँ बेचना है", session_id=None)
print("turn1:", r1["status"], "ask:", r1.get("ask_field"), "->", r1["reply"])
sid = r1["session_id"]
r2 = conversation.handle_message(db, text="50 क्विंटल", session_id=sid)
print("turn2:", r2["status"], "ask:", r2.get("ask_field"), "->", r2["reply"])
r3 = conversation.handle_message(db, text="हरदोई", session_id=sid)
print("turn3:", r3["status"], "verdict:", r3.get("card", {}).get("verdict"))
db.close()
print("\nOK")
