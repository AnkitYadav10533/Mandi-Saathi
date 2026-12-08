# 3-minute live demo script

**Setup (before the jury):** backend running (`uvicorn app.main:app --port 8010`),
frontend running (`npm run dev`), browser open at the home page, mic allowed in
Chrome/Edge. Everything in **free/demo mode** — no keys needed.

### 0:00 — The problem (20s)
> "A UP farmer with a keypad phone can't answer one question: *sell today or
> wait?* The data exists — Agmarknet prices, MSP, cold-store schemes — but never
> reaches him as one answer for *his* crop, *his* road, in *his* language."

### 0:20 — Ask by voice (Hindi) (40s)
On **/consult**, tap 🎤 and say:
> "मेरे पास बाराबंकी में 120 क्विंटल आलू है, कोल्ड स्टोर में रखा है। क्या आज बेच दूँ या रुकूँ?"

Point out, as the card appears:
- It **understood** crop/qty/village/storage — no form.
- **Progress steps** are real (prices → freight → sell/hold → advice).
- The **verdict card**: SELL/HOLD/SPLIT, **net in hand** (not just mandi price),
  the **3 best-net mandis after freight**, the **7-day P10/P50/P90 band**, and the
  **scheme with its official source and date**.
- The **⚠ demo-data badge** — "we label sample data, we never fake live prices."

### 1:00 — Split, and honesty (30s)
Type: `paddy 80 quintal Gorakhpur` → show a **SPLIT** (sell 31 / hold 49) sized to
the downside, with the **paddy MSP** window and source. Note the **limitations**
box and "no guarantee of future price" line — *honest by design*.

### 1:30 — Insufficient data (20s)
> "When history is thin, it doesn't bluff." Show a case that returns
> **INSUFFICIENT_DATA** → comparisons only + Kisan Call Centre 1800-180-1551.

### 1:50 — One backend, three channels (40s)
> "The maths is deterministic; the AI only phrases it. The **same** backend
> endpoint answers the website, the web voice assistant, and the **keypad-phone
> IVR** (Asterisk + FreePBX) — no duplicated logic. Here's the dialplan and the
> AGI bridge calling `/api/voice/ask`." (Show `ivr/extensions_custom.conf` +
> `ivr/mandi_bridge.py`.)

### 2:30 — Free & real (30s)
> "Runs at ₹0 with no keys: browser voice, sample prices, mocked-and-labelled AI.
> Add a free data.gov.in key for live prices, a Sarvam key for phone speech, a
> SIP trunk for real calls. 14 backend tests green, including this exact
> scenario."

**Backup:** if the mic fails, type the Hindi sentence — same result. If the
network is down, the sample data still gives a full answer offline.
