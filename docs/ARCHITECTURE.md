# Architecture

## One backend, three channels

```
          Web chat ─┐
         Web voice ─┤→  POST /api/conversation/message      (text)
              IVR ──┘        or  /api/voice/ask              (audio)
                                   │
                      services/conversation.py  ── accumulates intent,
                                   │                asks one question at a time
                                   ▼
                      services/advisory.py  ── orchestrates:
            ┌──────────────┬───────────────┬──────────────┬─────────────┐
            ▼              ▼               ▼              ▼             ▼
      intent.py     mandi_data.py    forecasting.py  recommendation  scheme.py
     (rules/LLM)   (Agmarknet/sample)  (P10/50/90)   (SELL/HOLD/…)  (schemes)
                          │ distance.py (OSRM/haversine)
                                   │
                      sarvam.py (chat phrasing / STT / TTS, demo-aware)
```

The channels differ **only** in transport (text vs audio in/out). The
recommendation is computed in exactly one place (`recommendation.py`); no channel
re-implements the maths. This is the "shared backend" requirement.

A fourth channel, the **Telegram bot** (`services/telegram.py`), joins the same
path. And when `OPENAI_API_KEY` is set, `services/openai_llm.py` becomes the
reasoning **brain** for the voice and Telegram channels:

```
  farmer (any language) → Sarvam STT → OpenAI (tool-calling) → Sarvam TTS → farmer
                                         │ tools = the SAME services:
                                         ├ get_advisory   → advisory.build_advisory
                                         ├ get_mandi_prices → mandi_data + recommendation
                                         └ get_schemes    → scheme.schemes_for
```

OpenAI phrases the answer in the farmer's own language but may state **only**
numbers returned by those tools — it is forbidden to invent a price, forecast,
verdict, or scheme. If OpenAI is unavailable (no key, no credits, or an error),
every channel falls back to the deterministic `conversation.py` engine, so the
"maths decides, the model only phrases" guarantee holds on both paths.

## Decision flow (recommendation.py)

```
intent + mandi quotes + forecast band
  ├─ enough price history?          no → INSUFFICIENT_DATA (show comparisons only)
  ├─ can he store it?               no → SELL at best-net mandi
  ├─ even the P10 hold gains?       yes → HOLD (+ re-check soon)
  └─ P50 gain beats risk buffer?    no → SELL now
                                    yes → SPLIT (hold fraction sized by downside)
```

- **Net per quintal** = modal price − freight(distance) − mandi charges.
- **Hold net** = P-price × (1 − storage loss) − rent − freight.
- **Confidence** from history coverage + relative band width.
- **Split sizing** = `upside / (upside + downside)`, clamped to [0.2, 0.8].

## Honesty guarantees

- The LLM is given the computed JSON and told to phrase it **without changing any
  number**; the deterministic template is always kept as ground truth and shown
  if the LLM is off/fails.
- Every result carries `data_source` (`agmarknet-live` | `sample-demo`) and the
  price date. Sample data is labelled in the UI.
- Sarvam/mandi failures return `provider: "error"` / clear messages — never a
  fabricated success.
- Schemes carry `verification_status` + `last_verified` + official source link;
  low confidence → Kisan Call Centre handoff.

## Data

- **Mandi prices:** Agmarknet via data.gov.in (`mandi_data._fetch_agmarknet`),
  cached per crop; fallback = `data/sample_history.csv` (seeded generator).
- **Distances:** OSRM public server, haversine×1.3 fallback.
- **Schemes:** `data/schemes.json` (curated, source-cited).
- **Persistence:** SQLite (`ConversationSession`, `SavedAdvice`); models avoid
  SQLite-only types for an easy Postgres migration (change `DATABASE_URL`).
