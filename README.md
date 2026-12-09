# KrishiSetu Mandi Saathi

KrishiSetu Mandi Saathi helps farmers compare mandi prices and reason about selling, waiting, or splitting a harvest. Farmers can use the web app, a Telegram bot, or the optional voice/IVR paths. All channels are intended to share the same FastAPI services and deterministic recommendation engine.

> **Data integrity rule:** prices, forecasts, transport estimates, and recommendations must come from backend data or calculations. AI can interpret or explain; it must not invent market facts. Mandi responses include a `data_source` and whether results are demo data.

## At a glance

| Area | Implementation |
|---|---|
| Web | Next.js App Router, React, TypeScript, Tailwind CSS |
| API | Python, FastAPI, Pydantic, SQLAlchemy |
| Database | SQLite by default; SQLAlchemy models also support PostgreSQL URLs |
| Market data | Agmarknet resource through data.gov.in; explicitly labelled sample fallback when live fetch fails |
| Decision logic | Deterministic Python services for net realization and SELL / HOLD / SPLIT / insufficient-data decisions |
| AI and voice | Sarvam chat, image inspection, speech-to-text, and text-to-speech; optional OpenAI tool-calling path |
| Authentication | Supabase Auth in the web client; Telegram identities are independent of website accounts |
| Other integrations | Telegram Bot API and OSRM routing, with a haversine fallback for distance |

## System architecture

```mermaid
flowchart LR
  Farmer[Farmer]
  Web[Next.js web app]
  TG[Telegram bot process]
  Voice[Browser voice / optional IVR]
  API[FastAPI]
  Auth[Supabase Auth]
  Conv[Conversation service]
  Adv[Advisory orchestration]
  Intent[Rule-based intent extraction]
  Reco[Deterministic recommendation engine]
  Mandi[Agmarknet data adapter]
  Forecast[Price history / forecast]
  Schemes[Curated scheme data]
  Sarvam[Sarvam AI]
  OpenAI[Optional OpenAI tools]
  DB[(SQLAlchemy database)]
  OSRM[OSRM routing]
  Govt[data.gov.in]
  Telegram[Telegram Bot API]

  Farmer --> Web
  Farmer --> TG
  Farmer --> Voice
  Web --> Auth
  Web --> API
  TG <--> Telegram
  TG --> API
  Voice --> API
  API --> Conv
  API --> Adv
  Conv --> Intent
  Conv --> DB
  Conv --> Adv
  Adv --> Mandi
  Adv --> Forecast
  Adv --> Reco
  Adv --> Schemes
  Mandi --> Govt
  Mandi --> OSRM
  Conv -. optional phrasing / extraction .-> Sarvam
  Voice -. audio .-> Sarvam
  API -. optional tool-calling .-> OpenAI
  API --> DB
```

### Request and decision flow

1. The channel sends text, a voice recording, a photo, or a structured tool request to a FastAPI router.
2. The conversation service merges recognized details into a session and asks for one missing required field at a time (crop, quantity, or village/district).
3. Advisory orchestration fetches mandi quotes, optional price history, and scheme matches.
4. The recommendation engine computes estimated net proceeds and a verdict. AI is outside the decision math; it may phrase supplied facts but cannot replace their values.
5. The API returns structured data including source, date, confidence, assumptions, and limitations. The web client renders the result and may request speech output.

The recommendation and mandi calculations live in backend services rather than being reimplemented in the browser or bot. A provider outage should result in a labelled unavailable/demo state, never fabricated live information.

## Components and ownership

### Frontend (`frontend/`)

- `app/` contains public pages, farmer workspace pages, auth continuation, tools, and dynamic detail routes.
- `components/` contains shared navigation, app frame, consultation, dashboard, settings, voice, and freshness UI.
- `lib/api.ts` is the browser's FastAPI client. It reads `NEXT_PUBLIC_API_BASE` and defaults to `http://127.0.0.1:8000`.
- `lib/supabase.ts` initializes the browser Supabase client from public URL/publishable-key environment variables. Never put a service-role or secret key in a `NEXT_PUBLIC_` variable.

Important route groups:

| Routes | Purpose |
|---|---|
| `/`, `/about`, `/how-it-works`, `/help`, `/privacy`, `/terms` | Public product and policy pages |
| `/language`, `/login`, `/register`, `/auth/continue` | Language and authentication flows |
| `/dashboard`, `/consultation`, `/consultation/[id]/analysis`, `/advice/[id]`, `/advice/[id]/chat`, `/my-advice` | Farmer consultation and advice journey |
| `/mandi-bhav`, `/mandi-bhav/[id]`, `/mandi-board` | Mandi price discovery and comparison |
| `/schemes`, `/schemes/[id]`, `/voice-assistant`, `/freshness` | Schemes, voice, and photo-based crop inspection |
| `/profile`, `/settings`, `/tools/*` | Farmer preferences and calculators |

### Backend (`backend/app/`)

- `main.py` creates the FastAPI application, CORS middleware, routers, and database tables on startup.
- `routers/` defines the HTTP boundary and validates request parameters.
- `services/` contains conversation state, advisory composition, recommendation math, mandi-data access, distance calculations, forecasting, schemes, Sarvam/OpenAI adapters, farmer/account linking, and Telegram behavior.
- `models.py` defines SQLAlchemy entities; `database.py` constructs the engine/session factory.
- `data/` stores crop aliases, mandi location references, curated scheme records, and clearly labelled sample price history.

### Telegram and voice channels

- Telegram runs as a separate long-polling process with `python -m app.telegram_bot` from `backend/`. It uses Telegram's user ID as the channel identity and calls shared conversation/advisory logic. A website account is not needed for bot use.
- Account linking requires explicit consent, a signed-in website account, a short-lived one-time token, and `WEBSITE_LINK_SIGNING_KEY`. It must not match profiles by name or unverified phone number.
- Browser voice uses the `/api/voice/*` routes and Sarvam when configured; browser speech APIs can provide a client-side fallback.
- IVR is a separate telephony channel under `ivr/`. A real phone line is not operational until Asterisk/FreePBX and a SIP/telephony provider are configured and tested.

### Freshness Saathi

`POST /api/freshness/analyze` validates and decodes an image, removes EXIF metadata by re-encoding it, and sends the image to Sarvam only after explicit user consent. The backend does not save the photo. Sarvam reports visible signs; it does not determine hidden spoilage or remaining shelf life. Numeric shelf-life references are limited to supported crop/storage combinations and require matching maturity and storage details. Mandi options are shown only when current Agmarknet rows are available; buyer availability is not verified.

## API surface

FastAPI publishes the live OpenAPI schema at `/openapi.json` and interactive docs at `/docs`.

| Endpoint | Method | Responsibility |
|---|---:|---|
| `/api/health` | GET | Application/configuration status; configured does not mean provider is reachable |
| `/api/conversation/message` | POST | Shared text conversation and advisory flow |
| `/api/conversation/reset` | POST | Clear accumulated intent for a session |
| `/api/conversation/progress-steps` | GET | Consultation progress labels |
| `/api/mandi/crops`, `/api/mandi/markets` | GET | Crop and market reference lists |
| `/api/mandi/prices`, `/api/mandi/board` | GET | Quotes, mandi comparison, distance, and net calculations |
| `/api/schemes` | GET | Crop/district scheme matches and source metadata |
| `/api/advice`, `/api/advice/save` | GET / POST | Saved advice retrieval and persistence |
| `/api/voice/status`, `/api/voice/stt`, `/api/voice/tts`, `/api/voice/ask` | GET / POST | Voice status, transcription, synthesis, and voice consultation |
| `/api/freshness/analyze` | POST | Consented image inspection and supported storage/market references |
| `/api/telegram/status`, `/api/telegram/start-link`, `/api/telegram/link/confirm` | GET / POST | Telegram configuration and secure website-account linking |
| `/api/tools/profit-simulator`, `/api/tools/buyer-offer`, `/api/tools/storage-optimizer` | POST | Deterministic farmer calculations |
| `/api/tools/transport-pooling/{join,summary,leave}` | POST | Anonymous opt-in transport-pool participation |

## Data and persistence

### Sources and fallback behavior

- **Mandi prices:** Agmarknet's data.gov.in resource. `_fetch_agmarknet` caches results per crop. If the provider is unavailable or rejects the key, `latest_prices` may return bundled sample rows with `data_source: "sample-demo"` and `is_demo_data: true`.
- **Distance:** OSRM route distance when available; local mandi coordinates and a haversine-based fallback are used when routing cannot provide a distance. If origin is unknown, freight should not be presented as a known amount.
- **Forecasting:** Price history is derived from fetched mandi rows; the forecaster uses the available history and should return no forecast when there is not enough evidence.
- **Schemes:** Curated local records in `backend/app/data/schemes.json`, with official links and verification metadata. This is not a live government-scheme API.
- **Freshness:** Reference ranges are source-backed rules, not an image-trained shelf-life prediction model.

### Database entities

`ConversationSession` stores accumulated intent and language. `SavedAdvice` stores a recommendation snapshot. Telegram profiles, account-link tokens, website Telegram handoffs, and transport-pool memberships have dedicated SQLAlchemy models. The default database is a local SQLite file (`backend/mandi_saathi.db`); `Base.metadata.create_all()` creates tables at startup.

For a hosted environment, set a durable PostgreSQL `DATABASE_URL` (and verify the dialect/migrations before treating it as production storage). A container's ephemeral filesystem is not durable storage for SQLite. Add backups and retention policies before storing real farmer records at scale.

## Configuration

Copy the example files and populate only the credentials required for the providers you enable:

```powershell
Copy-Item backend/.env.example backend/.env
Copy-Item frontend/.env.local.example frontend/.env.local
```

### Backend variables

| Variable | Use |
|---|---|
| `DATABASE_URL` | SQLAlchemy database connection; defaults to local SQLite |
| `CORS_ORIGINS` | Comma-separated exact frontend origins |
| `DATA_GOV_IN_API_KEY` | Agmarknet/data.gov.in access; API key must be authorized for the resource |
| `AGMARKNET_RESOURCE_ID` | Government resource identifier |
| `SARVAM_API_KEY`, `SARVAM_BASE_URL`, `SARVAM_CHAT_MODEL`, `SARVAM_VISION_MODEL`, `SARVAM_STT_MODEL`, `SARVAM_TTS_MODEL` | Sarvam text, photo, and speech integrations |
| `OPENAI_API_KEY`, `OPENAI_MODEL` | Optional tool-calling conversation path |
| `TELEGRAM_BOT_TOKEN`, `TELEGRAM_API_BASE`, `TELEGRAM_BOT_USERNAME` | Telegram bot process |
| `WEBSITE_LINK_SIGNING_KEY` | Signs consent-bound website/Telegram link assertions |
| `SUPABASE_URL`, `SUPABASE_PUBLISHABLE_KEY` | Backend-side verification of a Supabase user token for linking |
| `FREIGHT_RATE_PER_Q_PER_KM`, `MANDI_CHARGE_PCT`, `RISK_BUFFER_PER_Q` | Recommendation assumptions, INR units |

### Frontend variables

| Variable | Use |
|---|---|
| `NEXT_PUBLIC_API_BASE` | FastAPI base URL; browser-visible and must not contain credentials |
| `NEXT_PUBLIC_SUPABASE_URL` | Supabase Auth project URL |
| `NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY` | Supabase publishable/anon key for browser auth; never a service-role key |

Keep `.env` and `.env.local` out of Git. The checked-in example files are templates only. Do not paste production credentials into source code, logs, screenshots, or public build variables unless they are explicitly intended for browser use.

## Run locally

Use separate terminals from the repository root.

### Backend

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env  # then edit provider settings as needed
uvicorn app.main:app --reload --port 8000
```

### Frontend

```powershell
cd frontend
npm install
Copy-Item .env.local.example .env.local  # set NEXT_PUBLIC_API_BASE to the backend URL
npm run dev
```

The frontend development script uses port **3007**. Set `CORS_ORIGINS` to include that exact origin, such as `http://localhost:3007`. Visit `http://localhost:3007`; the API is at `http://127.0.0.1:8000` and docs at `http://127.0.0.1:8000/docs` unless you choose other ports.

### Telegram bot

After the backend is available and `TELEGRAM_BOT_TOKEN` is set:

```powershell
cd backend
.\.venv\Scripts\Activate.ps1
python -m app.telegram_bot
```

Run one polling process per bot token. The bot uses the same database and FastAPI services as the web experience.

## Build and verification

```powershell
cd frontend
npm run build
npm exec tsc -- --noEmit

cd ../backend
python -m compileall -q app
pytest -q
```

Provider checks should be performed against their real endpoints without printing credentials. `/api/health` reports whether keys are configured; it does not perform a live provider health check. Inspect `data_source` and `is_demo_data` on mandi responses to distinguish real records from sample fallback.

## Deployment topology

Recommended split deployment:

- **Vercel:** Next.js frontend, project root `frontend`, with `NEXT_PUBLIC_API_BASE` set to the public Railway API URL and Supabase public Auth variables set for browser use.
- **Railway:** FastAPI service, root `backend`, start command `uvicorn app.main:app --host 0.0.0.0 --port $PORT`; configure server-only provider keys, exact Vercel origin in `CORS_ORIGINS`, and durable PostgreSQL storage.
- **Telegram worker:** separate Railway worker/service running `python -m app.telegram_bot`, with the same backend variables and database, and exactly one poller for the token.
- **IVR:** separate Asterisk/FreePBX host; do not present PSTN calling as enabled until telephony has been configured and tested.

Deployment readiness requires confirming the Railway/Vercel projects and domains, environment variables, CORS, provider credentials, database durability, health checks, and the public API route from the deployed frontend. Creating a project or seeing a key in an environment does not prove the provider integration works.

## Current limitations

- The current workspace's data.gov.in credential was rejected with HTTP 403 during live verification; mandi requests therefore returned clearly marked `sample-demo` rows. Replace it with an authorized key before using live mandi values.
- Telegram account linking is disabled until `WEBSITE_LINK_SIGNING_KEY` is configured. Telegram-only bot access is separate from account linking.
- Shelf-life days are conditional reference estimates for supported cases; image analysis does not calculate a general-purpose remaining-life prediction.
- Scheme data is curated locally, not fetched from a live schemes API.
- IVR/PSTN service needs separate telephony infrastructure and carrier configuration.
#   M a n d i - S a a t h i  
 