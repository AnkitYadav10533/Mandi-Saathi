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
from pathlib import Path
from typing import Optional

import httpx

from ..config import DATA_DIR, get_settings
from .distance import distance_to_mandi, resolve_village_latlon
from .recommendation import MandiQuote

_AGMARKNET_URL = "https://api.data.gov.in/resource/{rid}"
_CACHE_TTL = 3600  # seconds
_live_cache: dict[str, tuple[float, list[dict]]] = {}


@lru_cache
def _crop_catalogue() -> list[dict]:
    return json.loads((DATA_DIR / "crops.json").read_text(encoding="utf-8"))["crops"]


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


@lru_cache
def _sample_rows() -> list[dict]:
    path = DATA_DIR / "sample_history.csv"
    rows = []
    with path.open(encoding="utf-8") as f:
        for r in csv.DictReader(f):
            rows.append({
                "date": r["date"],
                "crop": r["crop"],
                "mandi": r["mandi"],
                "district": r["district"],
                "min_price": float(r["min_price"]),
                "modal_price": float(r["modal_price"]),
                "max_price": float(r["max_price"]),
            })
    return rows


# --------------------------------------------------------------------------- #
# Public API
# --------------------------------------------------------------------------- #
def latest_prices(crop_key: str) -> tuple[list[dict], str]:
    """Latest price per mandi for a crop. Returns (rows, source)."""
    s = get_settings()
    if s.agmarknet_enabled:
        live = _fetch_agmarknet(crop_key)
        if live:
            return live, "agmarknet-live"
    # Fallback: most recent sample date per mandi.
    by_mandi: dict[str, dict] = {}
    for r in _sample_rows():
        if r["crop"] != crop_key:
            continue
        cur = by_mandi.get(r["mandi"])
        if cur is None or r["date"] > cur["date"]:
            by_mandi[r["mandi"]] = r
    return list(by_mandi.values()), "sample-demo"


def price_history(crop_key: str, mandi: str, window: int = 30) -> list[float]:
    """Oldest-first modal-price series for a crop-mandi (sample history).

    Live Agmarknet exposes only current prices, so history uses the bundled
    sample series. This is labelled wherever a forecast is shown.
    """
    series = sorted(
        (r for r in _sample_rows() if r["crop"] == crop_key and r["mandi"] == mandi),
        key=lambda r: r["date"],
    )
    return [r["modal_price"] for r in series][-window * 4:]  # keep enough for horizon ratios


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
        quotes.sort(key=lambda q: (q.distance_km is None, q.distance_km or 1e9))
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
        r = httpx.get(url, params=params, timeout=10.0)
        r.raise_for_status()
        recs = r.json().get("records", [])
    except Exception:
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
