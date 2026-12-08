# Telegram farmer bot

A fourth channel on the **same** backend — not a second assistant. A farmer
opens the bot, presses **/start**, and is advising within seconds. No website
account is ever required; Telegram's authenticated user id is the identity.

Every question routes through the shared `conversation.handle_message`
(sell/hold/split engine), `mandi_data` and `scheme` — identical maths to the
website and IVR. The LLM only phrases; the backend decides.

When `OPENAI_API_KEY` is set (with credits), free-text questions are handled by
the OpenAI brain (`services/openai_llm.py`) instead — it replies in the farmer's
own language but calls the same backend tools for every number, and falls back
to `conversation.handle_message` if OpenAI is unavailable. Either way, no number
is invented.

## Run it (free)

1. In Telegram, message **@BotFather** → `/newbot` → copy the token.
2. Put it in `backend/.env`:  `TELEGRAM_BOT_TOKEN=123456:ABC...`
3. Start the bot (shares the running backend's DB):

   ```powershell
   cd backend
   ..\.venv\Scripts\python.exe -m app.telegram_bot
   ```

It uses **long-polling** — no public webhook, no open port, works behind NAT.
Without a token the command exits with a clear message; nothing is faked.

> Spoken STT/TTS is **not** used in Telegram (it's text chat). Text answers work
> fully in demo mode. A `SARVAM_API_KEY` only improves free-text understanding
> (LLM intent extraction) — the rule-based extractor already handles the common
> Hindi/English cases without it.

## Commands

| Command | Does |
|---|---|
| `/start` | Create/greet profile, choose language, one-time privacy consent |
| `/help` | List commands |
| `/profile` | Show stored info; buttons to set name, toggle notifications, link website, delete data |
| `/language` | Switch हिंदी / English |
| `/myadvice` | Last 10 saved consultations |
| `/mandi <crop>` | Top-3 nearby mandis with net-in-hand (uses the real data integration) |
| `/schemes <crop>` | Matching govt schemes, each with its official source + verification status |
| `/disconnect` | Delete **all** your data (confirmation required) |
| `/link` | Get a one-time code to link a website account |

Plain text (no slash) = ask anything, e.g.
*"मेरे पास बाराबंकी में 120 क्विंटल आलू है, आज बेचूँ या रुकूँ?"*

## Languages

हिंदी and English. Awadhi/Bhojpuri speakers are served via the Hindi model —
Sarvam has no distinct Awadhi code, so the bot does **not** claim a separate
Awadhi capability; it says Hindi covers them.

## Privacy & consent

- To answer, the bot needs crop/quantity/district — asked one at a time, only
  when needed (via the shared engine), used for that question.
- Persisting those to your **profile** (so you don't repeat them) is **optional**
  and asked once at `/start`. Decline and everything still works.
- Proactive notifications are **off by default** and require explicit opt-in in
  `/profile`. (No notifier is shipped; the consent flag gates any future one.)
- `/disconnect` deletes profile + conversation + saved advice permanently.
- The bot **never** asks for Aadhaar, bank passwords, or OTPs.
- The bot token lives only in `backend/.env`.

## Secure website linking

No auto-matching by name or phone. The farmer runs `/link` in Telegram → gets a
**single-use code valid 15 minutes**. Logged in on the website, they enter it:

```
POST /api/telegram/link/confirm   {
  "token": "<code>",
  "website_assertion": "<short-lived signed assertion from website auth>"
}
→ { "status": "linked" | "invalid" | "expired" | "used" }
```

The assertion must be signed with `WEBSITE_LINK_SIGNING_KEY` and include the
authenticated account subject, the matching Telegram code, a five-minute
expiry, the expected audience, and explicit consent. The website currently has
no verified account-login service to issue that assertion, so linking remains
disabled until one is configured. Consultation history keyed to the Telegram
id is preserved.

## Acceptance tests

`backend/tests/test_telegram.py` covers all 8 spec criteria (start with no
account, saved context across turns, language persistence, mandi data
integration, deterministic verdict, secure single-use linking, disconnect +
deletion, and consent-gated persistence). Run:

```powershell
cd backend
..\.venv\Scripts\python.exe -m pytest tests/test_telegram.py -q
```
