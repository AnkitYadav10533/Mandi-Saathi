"""Which crops are in their harvest/sale season in a given month.

`arrival_months` in crops.json is the real UP window when a farmer actually has
the crop to sell. The Mandi Board uses this to show only crops worth a decision
right now. Pure logic — no network, no state.
"""
from __future__ import annotations

import datetime as dt
from typing import Optional

from .mandi_data import _crop_catalogue

_SEASON_HI = {"rabi": "रबी", "kharif": "खरीफ", "both": "रबी व खरीफ"}
_SEASON_EN = {"rabi": "Rabi", "kharif": "Kharif", "both": "Rabi & Kharif"}


def current_month() -> int:
    return dt.date.today().month


def in_season(crop_key: str, month: Optional[int] = None) -> bool:
    m = month or current_month()
    crop = next((c for c in _crop_catalogue() if c["key"] == crop_key), None)
    return bool(crop and m in crop.get("arrival_months", []))


def crops_in_season(month: Optional[int] = None) -> list[dict]:
    """Full crop records whose sale window includes `month` (default: today)."""
    m = month or current_month()
    return [c for c in _crop_catalogue() if m in c.get("arrival_months", [])]


def season_label(month: Optional[int] = None) -> dict:
    """Bilingual label for the seasons in play this month."""
    m = month or current_month()
    seasons = {c.get("season", "rabi") for c in crops_in_season(m)}
    key = "both" if (seasons == {"rabi", "kharif"} or "both" in seasons) else (
        next(iter(seasons), "rabi"))
    return {"month": m, "hi": _SEASON_HI[key], "en": _SEASON_EN[key]}


if __name__ == "__main__":  # ponytail: one runnable check for the season filter.
    assert in_season("paddy", 11) and not in_season("paddy", 6)
    assert in_season("onion", 12) and in_season("onion", 4)
    assert {c["key"] for c in crops_in_season(12)} == {"paddy", "onion"}
    assert {c["key"] for c in crops_in_season(4)} == {"wheat", "mustard", "onion"}
    print("season.py self-check ok")
