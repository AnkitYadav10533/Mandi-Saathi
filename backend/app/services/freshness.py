"""Visible produce inspection, supported-condition shelf references, and live sale options."""
from __future__ import annotations

from ..config import get_settings
from .mandi_data import nearby_quotes
from .recommendation import CostAssumptions, compute_mandi_net
from .sarvam import inspect_produce_image

_CROPS = {"potato", "onion", "tomato", "wheat", "paddy", "mustard"}
_CONDITIONS = {
    "potato": {"days": [21, 35], "temp": [6, 8], "humidity": [95, 100],
               "label": "Early-crop potatoes at 7°C and 98% RH",
               "source": "https://postharvest.ucdavis.edu/produce-facts-sheets/potato"},
    "tomato": {"days": [8, 10], "temp": [7, 10], "humidity": [90, 95],
               "label": "Firm-ripe tomato at 7–10°C and 90–95% RH",
               "source": "https://postharvest.ucdavis.edu/ar/produce-facts-sheets/tomato"},
    "onion_mild": {"days": [15, 30], "temp": [0, 1], "humidity": [65, 70],
                   "label": "Mild dry onion at 0°C and 65–70% RH",
                   "source": "https://postharvest.ucdavis.edu/ar/produce-facts-sheets/onions-dry"},
    "onion_pungent": {"days": [180, 270], "temp": [0, 1], "humidity": [65, 70],
                      "label": "Pungent dry onion at 0°C and 65–70% RH",
                      "source": "https://postharvest.ucdavis.edu/ar/produce-facts-sheets/onions-dry"},
}


def _image_findings(data: dict, crop_hint: str | None) -> dict:
    crop_key = str(data.get("crop_key") or "uncertain").lower().strip()
    if crop_hint:
        crop_key = crop_hint
    if crop_key not in _CROPS:
        crop_key = "uncertain"
    condition = str(data.get("visual_condition") or "uncertain").lower().strip()
    if condition not in {"good", "watch", "sell_soon", "uncertain"}:
        condition = "uncertain"
    stage = str(data.get("maturity_stage") or "unknown").lower().strip()
    if stage not in {"firm_ripe", "mature_green", "overripe", "unripe", "unknown"}:
        stage = "unknown"
    signs = data.get("visible_signs")
    signs = [str(x).strip()[:120] for x in signs[:4] if str(x).strip()] if isinstance(signs, list) else []
    return {
        "crop": crop_key,
        "image_usable": data.get("image_usable") is True,
        "visual_condition": condition,
        "maturity_stage": stage,
        "visible_signs": signs,
        "note": str(data.get("note") or "")[:240],
    }


def _shelf_life(crop: str, visual_condition: str, maturity_stage: str,
                onion_type: str | None, potato_type: str | None,
                storage_condition: str,
                days_since_harvest: int | None,
                temperature_c: float | None, humidity_pct: float | None) -> dict:
    key = f"onion_{onion_type}" if crop == "onion" and onion_type in {"mild", "pungent"} else crop
    reference = _CONDITIONS.get(key)
    if not reference:
        return {"status": "reference_unavailable", "remaining_days": None,
                "reference_days": None, "storage_conditions": None, "source": None}
    common = {"reference_days": reference["days"],
              "storage_conditions": reference["label"], "source": reference["source"]}
    if visual_condition in {"sell_soon", "watch", "uncertain"}:
        return {"status": "visual_quality_limits_estimate", "remaining_days": None, **common}
    if crop == "tomato" and maturity_stage != "firm_ripe":
        return {"status": "maturity_stage_needed", "remaining_days": None, **common}
    if crop == "potato" and potato_type != "early":
        return {"status": "crop_type_needed", "remaining_days": None, **common}
    if (storage_condition != "cold_store" or days_since_harvest is None
            or temperature_c is None or humidity_pct is None
            or not reference["temp"][0] <= temperature_c <= reference["temp"][1]
            or not reference["humidity"][0] <= humidity_pct <= reference["humidity"][1]):
        return {"status": "storage_conditions_needed", "remaining_days": None, **common}
    remaining = [max(0, day - days_since_harvest) for day in reference["days"]]
    return {"status": "estimated_under_reference_conditions", "remaining_days": remaining, **common}


def analyze(image_bytes: bytes, *, crop_hint: str | None, location: str,
            quantity_q: float, language_code: str, onion_type: str | None,
            potato_type: str | None,
            storage_condition: str, days_since_harvest: int | None, temperature_c: float | None,
            humidity_pct: float | None) -> dict:
    vision = inspect_produce_image(image_bytes, language_code=language_code,
                                   crop_hint=crop_hint)
    if vision.get("provider") != "sarvam":
        return {"status": "vision_unavailable", "provider": vision.get("provider")}
    findings = _image_findings(vision["data"], crop_hint)
    if not findings["image_usable"] or findings["crop"] == "uncertain":
        return {"status": "retake_or_select_crop", "visual": findings,
                "shelf_life": None, "market": {"status": "not_ready", "quotes": []}}

    shelf = _shelf_life(findings["crop"], findings["visual_condition"],
                        findings["maturity_stage"], onion_type, potato_type,
                        storage_condition, days_since_harvest,
                        temperature_c, humidity_pct)
    settings = get_settings()
    quotes, source = nearby_quotes(findings["crop"], location, limit=10)
    market_rows = []
    # Use only current government data here; never turn the general demo fallback
    # in mandi_data into a sell recommendation.
    if source == "agmarknet-live":
        costs = CostAssumptions(
            freight_rate_per_q_per_km=settings.freight_rate_per_q_per_km,
            mandi_charge_pct=settings.mandi_charge_pct,
            risk_buffer_per_q=settings.risk_buffer_per_q,
        )
        for quote in quotes:
            net = compute_mandi_net(quote, quantity_q, costs)
            market_rows.append({
                "mandi": quote.name, "district": quote.district,
                "modal_price": quote.modal_price, "price_date": quote.price_date,
                "distance_km": quote.distance_km,
                "distance_unknown": quote.distance_km is None,
                "net_per_q": net.net_per_q if quote.distance_km is not None else None,
                "net_total": net.net_total if quote.distance_km is not None else None,
            })
        market_rows.sort(key=lambda row: row["net_per_q"] if row["net_per_q"] is not None else float("-inf"), reverse=True)
    return {
        "status": "ok", "visual": findings, "shelf_life": shelf,
        "market": {"status": "ok" if market_rows else "live_data_unavailable",
                   "data_source": source if source == "agmarknet-live" else "unavailable",
                   "quotes": market_rows[:5],
                   "origin_needed": any(row["distance_unknown"] for row in market_rows),
                   "note": "Ranked by estimated net after freight and mandi charges; buyer availability is not verified."},
        "quantity_q": quantity_q,
    }
