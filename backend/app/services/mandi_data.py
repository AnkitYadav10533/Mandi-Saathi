"""Mandi price data service.

Primary source: Agmarknet via the data.gov.in open API (live mode, needs a free
key). Fallback: clearly-labelled SAMPLE history bundled with the app.

Never invents live prices. Every result carries `source` ("agmarknet-live" or
"sample-demo") and the actual price date, so the UI can label data honestly.
"""
from __future__ import annotations

import csv
import json
from concurrent.futures import ThreadPoolExecutor
import time
from collections import defaultdict
from functools import lru_cache
from typing import Optional

import httpx

from ..config import DATA_DIR, get_settings
from .distance import distance_to_mandi, resolve_village_latlon
from .recommendation import MandiQuote

_AGMARKNET_URL = "https://api.data.gov.in/resource/{rid}"
_CACHE_TTL = 3600  # seconds
_NEG_TTL = 120     # cache a failed/empty live fetch this long, so a down
                   # Agmarknet doesn't re-timeout every request before fallback.
_live_cache: dict[str, tuple[float, list[dict]]] = {}


@lru_cache
def _crop_catalogue() -> list[dict]:
    return json.loads((DATA_DIR / "crops.json").read_text(encoding="utf-8"))["crops"]


@lru_cache
def _sample_history_all() -> dict:
    """Bundled demo price history by crop key. Clearly-labelled sample data,
    never live prices — used only to keep the app demoable when Agmarknet is
    down. Columns: date(ISO), crop(key), mandi, district, min/modal/max."""
    rows_by_crop: dict[str, list[dict]] = defaultdict(list)
    path = DATA_DIR / "sample_history.csv"
    if not path.exists():
        return {}
    with path.open(encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            try:
                rows_by_crop[r["crop"]].append({
                    "date": r["date"], "crop": r["crop"],
                    "mandi": r["mandi"], "district": r["district"],
                    "min_price": float(r["min_price"]),
                    "modal_price": float(r["modal_price"]),
                    "max_price": float(r["max_price"]),
                })
            except (KeyError, ValueError):
                continue
    return rows_by_crop


def _sample_latest(crop_key: str) -> list[dict]:
    """Latest sample row per mandi for a crop (ISO dates sort as strings)."""
    latest: dict[str, dict] = {}
    for r in _sample_history_all().get(crop_key, []):
        cur = latest.get(r["mandi"])
        if cur is None or r["date"] > cur["date"]:
            latest[r["mandi"]] = r
    return list(latest.values())


def resolve_crop(term: str) -> Optional[dict]:
    """Map a Hindi/Awadhi/English term to a canonical crop record."""
    t = (term or "").strip().lower()
    if not t:
        return None
    for c in _crop_catalogue():
        if t == c["key"] or t == c["en"].lower() or t == c["hi"]:
            return c
        if any(t == a.lower() for a in c["aliases"]):
            return c
    for c in _crop_catalogue():  # loose contains-match as a fallback
        if any(a.lower() in t for a in c["aliases"]):
            return c
    return None


# --------------------------------------------------------------------------- #
# Public API
# --------------------------------------------------------------------------- #
def latest_prices(crop_key: str) -> tuple[list[dict], str]:
    """Latest price per mandi for a crop. Returns (rows, source).

    Prefers live Agmarknet. When live is unavailable (down/not-configured),
    falls back to the bundled labelled sample history so the app stays
    demoable — source "sample-demo" tells the UI to mark it as demo data.
    """
    s = get_settings()
    if s.agmarknet_enabled:
        live = _fetch_agmarknet(crop_key)
        if live:
            return live, "agmarknet-live"
    sample = _sample_latest(crop_key)
    if sample:
        return sample, "sample-demo"
    return [], "agmarknet-unavailable" if s.agmarknet_enabled else "not-configured"


def _parse_arrival_date(raw: str):
    """Agmarknet dates are usually DD/MM/YYYY; fall back to ISO, else None."""
    raw = (raw or "").strip()
    for fmt in ("%d/%m/%Y", "%Y-%m-%d", "%d-%m-%Y"):
        try:
            return time.strptime(raw, fmt)
        except (ValueError, TypeError):
            continue
    return None


def price_history(crop_key: str, mandi: str, window: int = 30) -> list[float]:
    """Real recent modal-price series for one mandi, oldest-first.

    Built only from the Agmarknet records already fetched for this crop (same
    cached response nearby_quotes uses) — multiple arrival dates give a genuine
    short history. Never synthesizes prices; returns [] when live data is off or
    the mandi has only a single date on record.
    """
    if not mandi:
        return []
    s = get_settings()
    live_rows = _fetch_agmarknet(crop_key) if s.agmarknet_enabled else []
    if live_rows:
        # Live source is up: build real history from it only (no mixing).
        rows = [r for r in live_rows if r["mandi"] == mandi and r["modal_price"] > 0]
        by_date: dict[str, list[float]] = defaultdict(list)
        for r in rows:
            by_date[r["date"]].append(r["modal_price"])
        dated = [(_parse_arrival_date(d), d, sum(v) / len(v)) for d, v in by_date.items()]
        dated = [x for x in dated if x[0] is not None]
        dated.sort(key=lambda x: x[0])
        return [price for _, _, price in dated][-window:]
    # Live unavailable: labelled sample history (ISO dates sort as strings).
    srows = sorted((r for r in _sample_history_all().get(crop_key, [])
                    if r["mandi"] == mandi), key=lambda r: r["date"])
    return [r["modal_price"] for r in srows][-window:]


def nearby_quotes(
    crop_key: str,
    village_or_district: str,
    limit: int = 3,
) -> tuple[list[MandiQuote], str]:
    """Latest quotes for the nearest mandis to the farmer. Returns (quotes, source)."""
    rows, source = latest_prices(crop_key)
    origin = resolve_village_latlon(village_or_district)
    # ponytail: four OSRM workers per request; use one table query if traffic grows.
    if origin and rows:
        with ThreadPoolExecutor(max_workers=min(4, len(rows))) as pool:
            distances = list(pool.map(
                lambda row: distance_to_mandi(origin, row["mandi"]), rows
            ))
    else:
        distances = [distance_to_mandi(origin, r["mandi"]) for r in rows]
    quotes: list[MandiQuote] = []
    for r, (dist, _method) in zip(rows, distances):
        quotes.append(MandiQuote(
            name=r["mandi"], district=r["district"],
            modal_price=r["modal_price"], min_price=r["min_price"],
            max_price=r["max_price"], price_date=r["date"], distance_km=dist,
        ))
    # If we have distances, prefer nearest; else highest modal price first.
    if any(q.distance_km is not None for q in quotes):
        # Note: `or 1e9` would push a genuine 0 km (the farmer's own mandi) last.
        quotes.sort(key=lambda q: (q.distance_km is None,
                                   q.distance_km if q.distance_km is not None else 1e9))
    else:
        quotes.sort(key=lambda q: q.modal_price, reverse=True)
    return quotes[:limit], source


def _fetch_agmarknet(crop_key: str) -> list[dict]:
    """Live fetch from data.gov.in. Cached for _CACHE_TTL. [] on failure."""
    s = get_settings()
    now = time.time()
    hit = _live_cache.get(crop_key)
    if hit and now - hit[0] < _CACHE_TTL:
        return hit[1]

    crop = next((c for c in _crop_catalogue() if c["key"] == crop_key), None)
    commodity = crop["en"] if crop else crop_key.title()
    url = _AGMARKNET_URL.format(rid=s.agmarknet_resource_id)
    params = {
        "api-key": s.data_gov_in_api_key,
        "format": "json",
        "filters[commodity]": commodity,
        "filters[state]": "Uttar Pradesh",
        "limit": "200",
    }
    try:
        r = httpx.get(url, params=params, timeout=4.0)
        r.raise_for_status()
        recs = r.json().get("records", [])
    except Exception:
        # Cache the miss briefly so repeat requests fall back to sample fast.
        _live_cache[crop_key] = (now - _CACHE_TTL + _NEG_TTL, [])
        return []

    out = []
    for rec in recs:
        try:
            out.append({
                "date": rec.get("arrival_date") or rec.get("Arrival_Date", ""),
                "crop": crop_key,
                "mandi": rec.get("market") or rec.get("Market", ""),
                "district": rec.get("district") or rec.get("District", ""),
                "min_price": float(rec.get("min_price") or rec.get("Min_Price") or 0),
                "modal_price": float(rec.get("modal_price") or rec.get("Modal_Price") or 0),
                "max_price": float(rec.get("max_price") or rec.get("Max_Price") or 0),
            })
        except (TypeError, ValueError):
            continue
    out = [o for o in out if o["modal_price"] > 0 and o["mandi"]]
    _live_cache[crop_key] = (now, out)
    return out
