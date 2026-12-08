"""Deterministic calculations for the farmer decision tools."""
from __future__ import annotations

from ..config import get_settings
from .forecasting import forecast_series
from .mandi_data import nearby_quotes, price_history, resolve_crop
from .recommendation import (
    CostAssumptions, Forecast, MandiQuote, compute_mandi_net, recommend,
)


def compare_buyer_offer(*, offer_per_q: float, best_mandi_net_per_q: float,
                        risk_buffer_per_q: float) -> dict:
    floor = best_mandi_net_per_q
    if offer_per_q >= floor:
        decision = "ACCEPT"
    elif offer_per_q >= floor - risk_buffer_per_q:
        decision = "NEGOTIATE"
    else:
        decision = "REJECT"
    return {
        "decision": decision,
        "offer_per_q": round(offer_per_q, 2),
        "minimum_profitable_per_q": round(floor, 2),
        "gap_per_q": round(offer_per_q - floor, 2),
        "risk_buffer_per_q": round(risk_buffer_per_q, 2),
    }


def break_even_mandi_price(*, current_net_per_q: float,
                            rent_per_q_per_day: float, horizon_days: int,
                            spoilage_fraction: float,
                            mandi_charge_fraction: float,
                            freight_per_q: float) -> float | None:
    denominator = (1 - spoilage_fraction) * (1 - mandi_charge_fraction)
    if denominator <= 0:
        return None
    return round((current_net_per_q + rent_per_q_per_day * horizon_days
                  + freight_per_q * (1 - spoilage_fraction)) / denominator, 2)


def estimate_transport_pool(*, our_quantity_q: float, other_farmers: int,
                            other_quantity_q: float, vehicle_cost: float) -> dict:
    total_q = our_quantity_q + other_quantity_q
    if total_q <= 0:
        raise ValueError("Total pooled quantity must be greater than zero.")
    if (other_farmers == 0) != (other_quantity_q == 0):
        raise ValueError("Enter both the number and combined quantity of other farmers.")
    our_share = vehicle_cost * our_quantity_q / total_q
    return {
        "other_farmers": other_farmers,
        "total_quantity_q": round(total_q, 2),
        "vehicle_cost": round(vehicle_cost, 2),
        "solo_cost": round(vehicle_cost, 2),
        "our_pooled_cost": round(our_share, 2),
        "other_farmers_pooled_cost": round(vehicle_cost - our_share, 2),
        "pooled_total_cost": round(vehicle_cost, 2),
        "our_savings": round(vehicle_cost - our_share, 2),
        "shares_total": round(vehicle_cost, 2),
    }


def _market(crop_text: str, location: str, limit: int = 10):
    crop = resolve_crop(crop_text)
    if not crop:
        return None, [], "unknown-crop", None
    quotes, source = nearby_quotes(crop["key"], location, limit=limit)
    s = get_settings()
    costs = CostAssumptions(
        freight_rate_per_q_per_km=s.freight_rate_per_q_per_km,
        mandi_charge_pct=s.mandi_charge_pct,
        risk_buffer_per_q=s.risk_buffer_per_q,
    )
    return crop, quotes, source, costs


def _best_quote(quotes: list[MandiQuote], quantity_q: float,
                costs: CostAssumptions):
    nets = sorted((compute_mandi_net(q, quantity_q, costs) for q in quotes),
                  key=lambda n: n.net_per_q, reverse=True)
    return nets[0] if nets else None


def _holding_net(future_price: float, *, forecast: Forecast,
                 best_net, costs: CostAssumptions) -> float:
    loss = costs.storage_loss_frac
    commission = costs.mandi_charge_pct / 100
    rent = costs.storage_rent_per_q_per_day * forecast.horizon_days
    remaining_quantity = 1 - loss
    return (future_price * remaining_quantity * (1 - commission) - rent
            - best_net.freight_per_q * remaining_quantity)


def _holding_breakdown(future_price: float, quantity_q: float, *,
                       forecast: Forecast, best_net,
                       costs: CostAssumptions) -> dict:
    gross = future_price * quantity_q
    spoilage = gross * costs.storage_loss_frac
    sale_value = gross - spoilage
    mandi_charges = sale_value * costs.mandi_charge_pct / 100
    freight = best_net.freight_per_q * quantity_q * (1 - costs.storage_loss_frac)
    rent = costs.storage_rent_per_q_per_day * forecast.horizon_days * quantity_q
    return {
        "expected_gross_revenue": round(gross, 2),
        "spoilage_loss": round(spoilage, 2),
        "freight": round(freight, 2),
        "mandi_charges": round(mandi_charges, 2),
        "storage_rent": round(rent, 2),
        "net_realization": round(sale_value - mandi_charges - freight - rent, 2),
    }


def profit_simulation(*, crop_text: str, location: str,
                      quantity_q: float) -> dict:
    crop, quotes, source, costs = _market(crop_text, location)
    if not crop:
        return {"status": "unknown_crop", "quotes": []}
    if not quotes:
        return {"status": "no_market_data", "crop": crop["key"], "quotes": []}
    best = _best_quote(quotes, quantity_q, costs)
    history = price_history(crop["key"], best.mandi) if best else []
    today = {
        "mandi": best.mandi, "price_date": best.price_date,
        "gross_revenue": round(best.modal_price * quantity_q, 2),
        "freight": round(best.freight_per_q * quantity_q, 2),
        "mandi_charges": round(best.mandi_charge_per_q * quantity_q, 2),
        "net_realization": best.net_total,
    }
    scenarios = []
    for days in (3, 5, 7):
        forecast = forecast_series(history, horizon_days=days) if history else None
        rec = recommend(crop=crop["key"], quantity_q=quantity_q,
                        quotes=quotes, costs=costs, forecast=forecast)
        supported = bool(forecast and forecast.coverage >= costs.min_history_coverage)
        expected = (_holding_net(forecast.p50, forecast=forecast, best_net=best, costs=costs)
                    if supported else None)
        hold_breakdown = (_holding_breakdown(
            forecast.p50, quantity_q, forecast=forecast, best_net=best, costs=costs)
            if supported else None)
        rec_d = rec.to_dict()
        split_total = None
        if supported and rec_d["verdict"] == "SPLIT":
            split_total = round(
                rec_d["sell_quantity_q"] * best.net_per_q
                + rec_d["hold_quantity_q"] * expected, 2)
        scenarios.append({
            "days": days,
            "supported": supported,
            "forecast": (forecast.__dict__ if supported else None),
            "expected_hold_net_per_q": round(expected, 2) if expected is not None else None,
            "expected_hold_net_total": round(expected * quantity_q, 2) if expected is not None else None,
            "holding_costs": hold_breakdown,
            "split_expected_net_total": split_total,
            "recommendation": rec_d,
        })
    return {
        "status": "ok", "crop": crop["key"], "crop_label": crop["hi"],
        "quantity_q": quantity_q, "data_source": source,
        "forecast_source": "bundled-historical-series",
        "is_demo_data": source == "sample-demo", "as_of": best.price_date,
        "today": today,
        "scenarios": scenarios,
        "limitations": (["Historical series is sample data; forecasts are illustrative."]
                         if source == "sample-demo" else []),
    }


def buyer_offer(*, crop_text: str, location: str, quantity_q: float,
                offer_per_q: float) -> dict:
    crop, quotes, source, costs = _market(crop_text, location)
    if not crop:
        return {"status": "unknown_crop", "quotes": []}
    if not quotes:
        return {"status": "no_market_data", "crop": crop["key"], "quotes": []}
    best = _best_quote(quotes, quantity_q, costs)
    result = compare_buyer_offer(
        offer_per_q=offer_per_q, best_mandi_net_per_q=best.net_per_q,
        risk_buffer_per_q=costs.risk_buffer_per_q,
    )
    return {
        "status": "ok", "crop": crop["key"], "crop_label": crop["hi"],
        "quantity_q": quantity_q, "data_source": source,
        "is_demo_data": source == "sample-demo", "as_of": best.price_date,
        "benchmark_mandi": best.mandi,
        "benchmark_net_per_q": best.net_per_q,
        "benchmark_net_total": best.net_total,
        **result,
        "assumption": "Buyer offer is farm-gate pickup; farmer transport cost is not deducted.",
    }


def storage_optimization(*, crop_text: str, location: str, quantity_q: float,
                         days: int, rent_per_q_per_day: float,
                         spoilage_percent: float) -> dict:
    crop, quotes, source, costs = _market(crop_text, location)
    if not crop:
        return {"status": "unknown_crop", "quotes": []}
    if not quotes:
        return {"status": "no_market_data", "crop": crop["key"], "quotes": []}
    costs.storage_rent_per_q_per_day = rent_per_q_per_day
    costs.storage_loss_frac = spoilage_percent / 100
    best = _best_quote(quotes, quantity_q, costs)
    history = price_history(crop["key"], best.mandi)
    forecast = forecast_series(history, horizon_days=days) if history else None
    rec = recommend(crop=crop["key"], quantity_q=quantity_q,
                    quotes=quotes, costs=costs, forecast=forecast)
    supported = bool(forecast and forecast.coverage >= costs.min_history_coverage)
    expected = (_holding_net(forecast.p50, forecast=forecast, best_net=best, costs=costs)
                if supported else None)
    hold_breakdown = (_holding_breakdown(
        forecast.p50, quantity_q, forecast=forecast, best_net=best, costs=costs)
        if supported else None)
    break_even = break_even_mandi_price(
        current_net_per_q=best.net_per_q,
        rent_per_q_per_day=rent_per_q_per_day,
        horizon_days=days,
        spoilage_fraction=spoilage_percent / 100,
        mandi_charge_fraction=costs.mandi_charge_pct / 100,
        freight_per_q=best.freight_per_q,
    )
    return {
        "status": "ok", "crop": crop["key"], "crop_label": crop["hi"],
        "quantity_q": quantity_q, "days": days, "data_source": source,
        "forecast_source": "bundled-historical-series",
        "is_demo_data": source == "sample-demo", "as_of": best.price_date,
        "today_net_total": best.net_total,
        "expected_hold_net_per_q": round(expected, 2) if expected is not None else None,
        "expected_hold_net_total": round(expected * quantity_q, 2) if expected is not None else None,
        "holding_costs": hold_breakdown,
        "break_even_mandi_price_per_q": break_even,
        "forecast": forecast.__dict__ if supported else None,
        "recommendation": rec.to_dict(),
        "limitations": (["Historical series is sample data; forecasts are illustrative."]
                         if source == "sample-demo" else []),
    }
