# 🌾 KrishiSetu Mandi Saathi

**Voice-first "sell today or wait?" advisor for farmers — on the website now, on a
keypad-phone IVR when the PBX is up.** Fuses live mandi prices, freight cost, a
quantile price forecast, and the right government scheme into one clear
**SELL / HOLD / SPLIT** verdict, in Hindi (Awadhi-friendly).

> **The maths decides, the AI only phrases it.** Every number traces to a data
> row; the LLM never invents a price, a scheme, or a forecast.

Team **Garuda Gliders** · AI Kaushal 2026.

---

## What's built

| Layer | Stack | Status |
|-------|-------|--------|
| Backend API | Python · FastAPI · SQLite (Postgres-ready) | ✅ working, 39 tests |
| Decision engine | Sell/Hold/Split + Insufficient-data, pure functions | ✅ unit-tested |
| Forecaster | numpy empirical-quantile (P10/P50/P90) + seasonal-naive; LightGBM optional | ✅ |
| Mandi data | Agmarknet (data.gov.in) live + labelled **sample** fallback | ✅ |
| Scheme Saathi | curated, source-cited UP/Centre schemes | ✅ |
| AI (Sarvam) | STT + TTS (any Indian language in/out) + chat phrasing — **demo mode with no key** | ✅ interface + demo |
| AI brain (OpenAI) | optional tool-calling orchestrator — any language, but pulls every number from the backend (never invents) | ✅ `services/openai_llm.py`; falls back to deterministic engine |
| Web app | Next.js · TS · Tailwind — Hindi-first, voice + text, advisory card | ✅ builds, E2E verified |
| Web voice | **browser Web Speech API (free)** + Sarvam when keyed | ✅ |
| IVR | Asterisk dialplan + AGI bridge to the **same** backend; one-command deploy | ✅ `ivr/install_asterisk.sh` (any Linux host) |
| Telegram bot | long-poll bot on the **same** backend; no website account needed | ✅ `python -m app.telegram_bot` (see `docs/TELEGRAM.md`) |

**Runs completely free** with no keys: AI is mocked (clearly labelled), mandi
prices use bundled sample data, web voice uses the browser. Add keys to go live.

---

## Quick start (two terminals)

### 1. Backend

```powershell
cd backend
python -m venv ..\.venv
..\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env          # optional; runs in demo mode without it
uvicorn app.main:app --port 8000
```

API: <http://127.0.0.1:8000>  ·  Docs: <http://127.0.0.1:8000/docs>  ·  Health: `/api/health`

> On this build the backend was run on **port 8010** because 8000 was already in
> use. Use any free port; point the frontend at it (below).

### 2. Frontend

```powershell
cd frontend
npm install
copy .env.local.example .env.local   # set NEXT_PUBLIC_API_BASE to your backend port
npm run dev
```

Web app: <http://localhost:3000> (this build used **3007**; see `frontend/package.json`).

---

## The acceptance scenario (works today, in demo mode)

Say or type:

> मेरे पास बाराबंकी में 120 क्विंटल आलू है, कोल्ड स्टोर में रखा है। क्या आज बेच दूँ या रुकूँ?

The app extracts crop = potato, qty = 120 q, village = Barabanki, storage = cold
store; compares the 3 best-net mandis; forecasts P10/P50/P90; returns a
**verdict card** (verdict, net-in-hand, sell/hold split, forecast band, mandi
table, scheme with source + date, limitations) and speaks it back. Follow-up
questions keep context. Same backend powers the IVR. All sample values are
labelled **"डेमो डेटा — असली भाव नहीं"**.

See `docs/DEMO_SCRIPT.md` for the 3-minute jury demo.

---

## Going live (optional, adds cost only where you choose)

| Capability | Env var(s) | Notes |
|------------|-----------|-------|
| Real mandi prices | `DATA_GOV_IN_API_KEY` | Free key from data.gov.in |
| AI phrasing / STT / TTS | `SARVAM_API_KEY` (+ model IDs) | Sarvam free trial credits; model IDs verified in `.env.example` |
| Phone calls | Asterisk + FreePBX (see `ivr/README.md`) | Linux VM; real PSTN needs a paid SIP trunk |
| Telegram bot | `TELEGRAM_BOT_TOKEN` (free from @BotFather) | `python -m app.telegram_bot`; see `docs/TELEGRAM.md` |
| Any-language AI brain | `OPENAI_API_KEY` (+ credits) | OpenAI orchestrates voice + Telegram in any language; numbers still from the backend. Needs account credits, else auto-falls back |

Everything degrades gracefully and **never fabricates** a live value: no key →
labelled demo/DTMF fallback, not a fake success. The OpenAI brain may state only
numbers the backend tools return; if it's unavailable the deterministic engine
answers instead.

---

## Project layout

```
backend/   FastAPI app, decision engine, forecaster, services, tests
frontend/  Next.js web app (home, consult, mandi, schemes, my-advice, …)
ivr/       Asterisk dialplan, AGI bridge, FreePBX install + verification guide
docs/      architecture, demo script, env reference
```

See `docs/ARCHITECTURE.md` for how web, web-voice, and IVR share one backend.

---

## Tests

```powershell
cd backend
..\.venv\Scripts\Activate.ps1
pytest -q          # 14 tests: engine (SELL/HOLD/SPLIT/INSUFFICIENT), forecaster, conversation
```

---

## Known limitations

- **Sample data** is seeded & illustrative, not live, until `DATA_GOV_IN_API_KEY` is set.
- **Forecaster** is empirical-quantile/seasonal-naive; it is *not* claimed to be a
  validated LightGBM model (LightGBM is optional and only centres the median).
- **Phone voice** needs a Sarvam key; without it the IVR uses a DTMF menu.
- **Real PSTN** calling needs a paid SIP trunk and KYC — not configured here.
- **Schemes** are curated and marked `needs_confirmation`; verify at the official
  source before relying on figures.
- **Auth** is optional/stubbed — the main experience never requires login.

## Roadmap

Live Agmarknet cache + daily pipeline · backtested forecaster with MAPE tracking ·
proactive crash-warning calls · verified-buyer marketplace · more crops & districts.
