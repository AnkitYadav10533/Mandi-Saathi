"""Road-distance estimation between the farmer's village and mandis.

Primary: OSRM public routing (free). Fallback: haversine great-circle distance
with a road-winding factor. Distances are always labelled as *estimates*.
"""
from __future__ import annotations

import json
import math
import time
from functools import lru_cache
from pathlib import Path
from typing import Optional

import httpx

from ..config import DATA_DIR, get_settings

_ROAD_FACTOR = 1.3  # great-circle -> approximate road distance
# ponytail: process-local circuit breaker. Once OSRM fails (down/slow), skip it
# for _OSRM_COOLDOWN seconds and use the instant haversine estimate, so a batch
# of mandi lookups doesn't pay the timeout per mandi. A few pairs tried right
# before a trip may stay haversine-cached until their lru entry ages out.
_OSRM_COOLDOWN = 300.0
_osrm_down_until = 0.0


@lru_cache
def _mandi_coords() -> dict[str, tuple[float, float]]:
    data = json.loads((DATA_DIR / "mandi_locations.json").read_text(encoding="utf-8"))
    return {m["name"]: (m["lat"], m["lon"]) for m in data["mandis"]}


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlmb = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dlmb / 2) ** 2
    return r * 2 * math.asin(math.sqrt(a))


# ponytail: process-local route cache; move to a shared TTL cache if the service runs across workers.
@lru_cache(maxsize=2048)
def osrm_distance_km(
    origin: tuple[float, float], dest: tuple[float, float]
) -> Optional[float]:
    """Road distance via OSRM. Returns None on any failure (caller falls back)."""
    s = get_settings()
    lon1, lat1 = origin[1], origin[0]
    lon2, lat2 = dest[1], dest[0]
    url = f"{s.osrm_base_url}/route/v1/driving/{lon1},{lat1};{lon2},{lat2}"
    try:
        r = httpx.get(url, params={"overview": "false"}, timeout=4.0)
        r.raise_for_status()
        data = r.json()
        if data.get("code") == "Ok" and data.get("routes"):
            return round(data["routes"][0]["distance"] / 1000.0, 1)
    except Exception:
        return None
    return None


def distance_to_mandi(
    farmer_latlon: Optional[tuple[float, float]], mandi_name: str
) -> tuple[Optional[float], str]:
    """Estimate km from the farmer to a mandi.

    Returns (distance_km_or_None, method). If the farmer's own location is
    unknown, we use the mandi's own-district town as the origin reference so a
    "same district" trip reads as a short local haul rather than zero.
    """
    coords = _mandi_coords()
    if mandi_name not in coords:
        return None, "unknown-mandi"
    dest = coords[mandi_name]
    if farmer_latlon is None:
        return None, "unknown-origin"
    global _osrm_down_until
    if time.time() >= _osrm_down_until:  # breaker closed: try OSRM
        osrm = osrm_distance_km(farmer_latlon, dest)
        if osrm is not None:
            return osrm, "osrm-road"
        _osrm_down_until = time.time() + _OSRM_COOLDOWN  # trip: stop trying
    gc = haversine_km(*farmer_latlon, *dest)
    return round(gc * _ROAD_FACTOR, 1), "haversine-estimate"


def resolve_village_latlon(village_or_district: str) -> Optional[tuple[float, float]]:
    """Best-effort: if the village name matches a known mandi district, use that
    town's coordinates as the farmer's reference point. Otherwise None.

    ponytail: district-centroid lookup only; wire a real geocoder (Nominatim is
    free) if village-level precision ever matters for freight.
    """
    coords_by_district = {}
    data = json.loads((DATA_DIR / "mandi_locations.json").read_text(encoding="utf-8"))
    for m in data["mandis"]:
        coords_by_district[m["district"].lower()] = (m["lat"], m["lon"])
        coords_by_district[m["name"].lower()] = (m["lat"], m["lon"])
    key = (village_or_district or "").strip().lower()
    return coords_by_district.get(key)
