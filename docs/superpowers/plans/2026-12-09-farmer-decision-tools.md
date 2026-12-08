# Farmer Decision Tools Implementation Plan

**Goal:** Add four practical calculators that reuse KrishiSetu's real mandi data and deterministic recommendation logic.

**Architecture:** A small FastAPI tools router calls a shared calculation service built on `mandi_data`, `forecasting`, and `recommendation`. Four Next.js routes call those endpoints and render bilingual, responsive forms/results in the existing workspace style. No new dependencies or database tables.

**Tech Stack:** FastAPI, Pydantic, existing recommendation/forecast services, Next.js App Router, TypeScript, Tailwind classes already in the project.

## Global Constraints

- Use configured Agmarknet data when available and clearly label sample/demo data.
- All financial outputs use deterministic backend calculations; Sarvam does not decide outcomes.
- Inputs are validated at the API boundary and calculations return explicit insufficient-data states.
- Transport pooling is an estimate tool in this version; it does not match or contact farmers.
- No new dependency or fake forecast/live price.

---

## Feature 1 — Profit simulator

Compare sell-today net realization with 3, 5, and 7-day hold scenarios and the deterministic split recommendation. Reuse best nearby mandi quotes, historical price series, forecast quantiles, cost assumptions, and `recommend()`. Show expected revenue, deductions, net, data source/date, and forecast limits. If price history is insufficient, show the current mandi comparison without inventing a hold forecast.

## Feature 2 — Buyer offer negotiator

Compare a farmer-entered buyer price per quintal against the best current mandi net per quintal. Use the configured recommendation risk buffer for a NEGOTIATE band; ACCEPT at/above mandi net, NEGOTIATE within the buffer below it, REJECT further below. Show the minimum benchmark, rupee gap, comparable mandi/date/source, and disclose that the offer assumes buyer pickup at the farm.

## Feature 3 — Smart storage optimizer

Compare immediate net sale with a selected 3–7 day storage scenario using farmer-entered storage rent and expected spoilage. Reuse the forecast and recommendation engine. Include spoilage, rent, selling costs, expected net, break-even future mandi price, and an insufficient-data result when history cannot support a forecast. Future mandi charges are included consistently with current net realization.

## Feature 4 — Transport pooling estimator

Accept trip distance, total vehicle charge, the farmer's quantity, the number of other farmers, and their combined quantity. Compute solo versus proportional pooled transport cost and per-farmer savings. Label the output as an estimate; live farmer matching, trip posting, and contact sharing are outside this release because the application has no verified account or trip coordination service.

## Build order and files

1. Add validated request models and calculation functions in `backend/app/services/farmer_tools.py`; add four endpoints in `backend/app/routers/tools.py`; register the router in `backend/app/main.py`.
2. Cover horizon comparisons, offer thresholds, storage break-even/insufficient history, and pooled-cost arithmetic in `backend/tests/test_farmer_tools.py`.
3. Add typed API calls in `frontend/lib/api.ts` and implement the four pages in `frontend/components/FarmerTools.tsx` with loading, error, empty, and data-source states.
4. Add routes under `frontend/app/tools/`, link them from the dashboard and workspace navigation, then run backend tests and frontend type/build checks.

## Acceptance checks

- Each tool calls the backend and renders its calculation result.
- Price-based tools display source/date and identify sample data; no historical forecast is shown as reliable when coverage is insufficient.
- Offer decisions and storage decisions use the same configured cost/risk assumptions as the recommendation engine.
- Pooling totals reconcile: pooled shares sum to total vehicle cost and savings equal solo cost minus pooled share.
- All four routes are navigable and usable at narrow mobile widths.
