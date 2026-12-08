# Environment variable reference

## Backend (`backend/.env`, copy from `.env.example`)

| Variable | Default | Purpose |
|----------|---------|---------|
| `APP_ENV` | `development` | App environment label |
| `DATABASE_URL` | `sqlite:///./mandi_saathi.db` | DB; swap for a Postgres URL in prod |
| `CORS_ORIGINS` | localhost:3000/3007 | Comma-separated allowed web origins |
| `SARVAM_API_KEY` | *(empty → demo)* | Enables live chat/STT/TTS |
| `SARVAM_CHAT_MODEL` | `sarvam-105b` | Chat model (verified current; `sarvam-m` is deprecated) |
| `SARVAM_STT_MODEL` | `saaras:v4` | Speech-to-text (Saaras) |
| `SARVAM_TTS_MODEL` | `bulbul:v3` | Text-to-speech (Bulbul) |
| `SARVAM_BASE_URL` | `https://api.sarvam.ai` | Sarvam API base |
| `DATA_GOV_IN_API_KEY` | *(empty → sample)* | Enables live Agmarknet prices |
| `AGMARKNET_RESOURCE_ID` | `9ef84268-…` | data.gov.in daily mandi price resource |
| `OSRM_BASE_URL` | `https://router.project-osrm.org` | Road-distance routing |
| `TELEGRAM_BOT_TOKEN` | *(empty → bot off)* | BotFather token; enables `python -m app.telegram_bot` |
| `TELEGRAM_API_BASE` | `https://api.telegram.org` | Telegram Bot API base |
| `WEBSITE_LINK_SIGNING_KEY` | *(empty → linking off)* | HMAC key the website auth service uses to sign Telegram-link assertions |
| `OPENAI_API_KEY` | *(empty → deterministic)* | Enables the OpenAI reasoning brain (any-language, tool-calling); needs account credits |
| `OPENAI_MODEL` | `gpt-4o-mini` | OpenAI model for the brain |
| `FREIGHT_RATE_PER_Q_PER_KM` | `0.9` | ₹/quintal/km freight assumption |
| `MANDI_CHARGE_PCT` | `2.5` | Mandi commission % |
| `RISK_BUFFER_PER_Q` | `10` | ₹/q a hold must beat to be worth it |

Auth header for all Sarvam calls: `api-subscription-key: <SARVAM_API_KEY>`.
(Contract verified against docs.sarvam.ai on 2026-12-08.)

## Frontend (`frontend/.env.local`, copy from `.env.local.example`)

| Variable | Default | Purpose |
|----------|---------|---------|
| `NEXT_PUBLIC_API_BASE` | `http://127.0.0.1:8000` | Backend base URL (set to your backend port) |

## IVR (inside the Linux VM)

| Variable | Where | Purpose |
|----------|-------|---------|
| `MANDI_BACKEND_URL` | `/etc/asterisk/globals_custom.conf` | Backend URL the AGI bridge calls |
| `MANDI_LANG` | same | Language code for STT/TTS (default `hi-IN`) |

**Never commit** real keys. `.env`, `.env.local`, and the DB are git-ignored.
