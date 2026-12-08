"""Sell / Hold / Split / Insufficient-data decision engine.

This is deterministic code. The LLM never computes or alters these numbers; it
only phrases the result. Every number here traces to a structured input.

Decision flow (from the product design):

    intent + mandi prices + forecast band
        -> enough price history?         no  -> INSUFFICIENT_DATA (compare only)
        -> can he store it?              no  -> SELL at best-net mandi
        -> does even the P10 hold gain?  yes -> HOLD (re-check soon)
        -> does P50 gain beat the buffer?no  -> SELL now
                                         yes -> SPLIT (size by downside)

All money is INR. Prices are per quintal; quantities in quintals.
"""
from __future__ import annotations

from dataclasses import dataclass, field, asdict
from enum import Enum
from typing import Optional


class Verdict(str, Enum):
    SELL = "SELL"
    HOLD = "HOLD"
    SPLIT = "SPLIT"
    INSUFFICIENT_DATA = "INSUFFICIENT_DATA"


class Confidence(str, Enum):
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


@dataclass
class MandiQuote:
    """One mandi's price and how far it is from the farmer."""
    name: str
    district: str
    modal_price: float            # ₹/quintal
    min_price: float
    max_price: float
    price_date: str               # ISO date the price is for
    distance_km: Optional[float] = None


@dataclass
class Forecast:
    """Quantile forecast for a crop-mandi, `horizon_days` ahead."""
    horizon_days: int
    p10: float
    p50: float
    p90: float
    history_days_available: int   # out of the last `history_window`
    history_window: int = 30
    method: str = "empirical-quantile"

    @property
    def coverage(self) -> float:
        if self.history_window <= 0:
            return 0.0
        return self.history_days_available / self.history_window


@dataclass
class CostAssumptions:
    freight_rate_per_q_per_km: float = 0.9   # ₹/quintal/km
    mandi_charge_pct: float = 2.5            # % of sale value
    risk_buffer_per_q: float = 10.0         # ₹/q a hold must beat to justify
    storage_rent_per_q_per_day: float = 1.0  # ₹/quintal/day (cold store)
    storage_loss_frac: float = 0.01         # fraction lost over the horizon
    min_history_coverage: float = 0.6       # need >=60% of recent days


@dataclass
class MandiNet:
    """Net realisation at one mandi for the farmer's quantity."""
    mandi: str
    district: str
    modal_price: float
    distance_km: Optional[float]
    freight_per_q: float
    mandi_charge_per_q: float
    net_per_q: float
    net_total: float
    price_date: str


@dataclass
class Recommendation:
    verdict: Verdict
    confidence: Confidence
    crop: str
    quantity_q: float
    best_mandi: Optional[str]
    best_district: Optional[str]
    current_net_per_q: Optional[float]
    current_net_total: Optional[float]
    sell_quantity_q: float
    hold_quantity_q: float
    forecast: Optional[dict]
    expected_hold_net_per_q: Optional[float]
    hold_gain_per_q_p50: Optional[float]
    hold_gain_per_q_p10: Optional[float]
    mandi_comparison: list[dict]
    reasons: list[str]
    assumptions: list[str]
    limitations: list[str]
    recheck_in_days: Optional[int] = None
    as_of: Optional[str] = None

    def to_dict(self) -> dict:
        d = asdict(self)
        d["verdict"] = self.verdict.value
        d["confidence"] = self.confidence.value
        return d


# --------------------------------------------------------------------------- #
# Core maths
# --------------------------------------------------------------------------- #
def compute_mandi_net(
    quote: MandiQuote, quantity_q: float, costs: CostAssumptions
) -> MandiNet:
    """Net realisation per quintal and total at one mandi.

    Current Net = Price*Qty - Transport - Mandi charges
    Transport is distance-based; when distance is unknown it is treated as 0
    and that is surfaced as a limitation by the caller.
    """
    dist = quote.distance_km or 0.0
    freight_per_q = dist * costs.freight_rate_per_q_per_km
    mandi_charge_per_q = quote.modal_price * (costs.mandi_charge_pct / 100.0)
    net_per_q = quote.modal_price - freight_per_q - mandi_charge_per_q
    return MandiNet(
        mandi=quote.name,
        district=quote.district,
        modal_price=quote.modal_price,
        distance_km=quote.distance_km,
        freight_per_q=round(freight_per_q, 2),
        mandi_charge_per_q=round(mandi_charge_per_q, 2),
        net_per_q=round(net_per_q, 2),
        net_total=round(net_per_q * quantity_q, 2),
        price_date=quote.price_date,
    )


def _confidence(forecast: Optional[Forecast], costs: CostAssumptions) -> Confidence:
    """Confidence from data coverage and band width (relative spread)."""
    if forecast is None or forecast.p50 <= 0:
        return Confidence.LOW
    spread = (forecast.p90 - forecast.p10) / forecast.p50  # relative band width
    cov = forecast.coverage
    if cov >= 0.85 and spread <= 0.10:
        return Confidence.HIGH
    if cov >= costs.min_history_coverage and spread <= 0.20:
        return Confidence.MEDIUM
    return Confidence.LOW


def _split_hold_fraction(upside_per_q: float, downside_per_q: float) -> float:
    """Fraction of quantity to HOLD in a SPLIT.

    Balance upside (P50 gain) against downside (loss vs P10). More downside ->
    hold less. Clamped to [0.2, 0.8] so a split is always a real split.

    ponytail: linear balance heuristic; tune thresholds against the backtest,
    swap for risk-parity sizing only if the backtest shows it matters.
    """
    denom = upside_per_q + max(downside_per_q, 0.0)
    if denom <= 0:
        return 0.2
    frac = upside_per_q / denom
    return max(0.2, min(0.8, frac))


def recommend(
    *,
    crop: str,
    quantity_q: float,
    quotes: list[MandiQuote],
    costs: CostAssumptions,
    forecast: Optional[Forecast] = None,
    can_store: bool = True,
    ability_to_wait: bool = True,
) -> Recommendation:
    """Produce a Sell/Hold/Split/Insufficient-data recommendation.

    `forecast` is for the best (highest-net) mandi over `forecast.horizon_days`.
    """
    assumptions = [
        f"Freight ₹{costs.freight_rate_per_q_per_km}/quintal/km (road distance).",
        f"Mandi charges {costs.mandi_charge_pct}% of sale value.",
        f"Prices are modal mandi prices for the dates shown.",
    ]
    limitations: list[str] = []
    reasons: list[str] = []

    if not quotes:
        return Recommendation(
            verdict=Verdict.INSUFFICIENT_DATA,
            confidence=Confidence.LOW,
            crop=crop, quantity_q=quantity_q,
            best_mandi=None, best_district=None,
            current_net_per_q=None, current_net_total=None,
            sell_quantity_q=0.0, hold_quantity_q=0.0,
            forecast=None, expected_hold_net_per_q=None,
            hold_gain_per_q_p50=None, hold_gain_per_q_p10=None,
            mandi_comparison=[],
            reasons=["No mandi price available for this crop and area."],
            assumptions=assumptions,
            limitations=["No mandi prices found — cannot compute net realisation."],
        )

    nets = [compute_mandi_net(q, quantity_q, costs) for q in quotes]
    nets.sort(key=lambda n: n.net_per_q, reverse=True)
    best = nets[0]
    comparison = [asdict(n) for n in nets[:3]]

    if any(n.distance_km is None for n in nets[:3]):
        limitations.append(
            "Distance to one or more mandis is unknown; freight for those is "
            "treated as ₹0 and the net may be overstated."
        )

    as_of = best.price_date

    # --- Branch 1: not enough history -> compare only, no forecast verdict ---
    history_ok = (
        forecast is not None
        and forecast.coverage >= costs.min_history_coverage
    )
    if not history_ok:
        limitations.append(
            "Not enough recent price history to forecast reliably "
            "(need ≥%d%% of the last %d days)."
            % (int(costs.min_history_coverage * 100),
               forecast.history_window if forecast else 30)
        )
        reasons.append(
            f"Best net today is at {best.mandi} "
            f"(₹{best.net_per_q}/q after freight & charges)."
        )
        reasons.append("Cannot say whether waiting helps — price history is thin.")
        return Recommendation(
            verdict=Verdict.INSUFFICIENT_DATA,
            confidence=Confidence.LOW,
            crop=crop, quantity_q=quantity_q,
            best_mandi=best.mandi, best_district=best.district,
            current_net_per_q=best.net_per_q,
            current_net_total=best.net_total,
            sell_quantity_q=0.0, hold_quantity_q=0.0,
            forecast=asdict(forecast) if forecast else None,
            expected_hold_net_per_q=None,
            hold_gain_per_q_p50=None, hold_gain_per_q_p10=None,
            mandi_comparison=comparison,
            reasons=reasons, assumptions=assumptions, limitations=limitations,
            as_of=as_of,
        )

    confidence = _confidence(forecast, costs)

    # --- Branch 2: can't store -> sell at best-net mandi --------------------
    if not can_store or not ability_to_wait:
        reasons.append(
            "Holding isn't an option (no storage / cannot wait), so take the "
            f"best net today: {best.mandi} at ₹{best.net_per_q}/q."
        )
        return Recommendation(
            verdict=Verdict.SELL, confidence=confidence,
            crop=crop, quantity_q=quantity_q,
            best_mandi=best.mandi, best_district=best.district,
            current_net_per_q=best.net_per_q,
            current_net_total=best.net_total,
            sell_quantity_q=quantity_q, hold_quantity_q=0.0,
            forecast=asdict(forecast),
            expected_hold_net_per_q=None,
            hold_gain_per_q_p50=None, hold_gain_per_q_p10=None,
            mandi_comparison=comparison,
            reasons=reasons, assumptions=assumptions, limitations=limitations,
            as_of=as_of,
        )

    # --- Hold economics at the best mandi -----------------------------------
    d = forecast.horizon_days
    loss = costs.storage_loss_frac
    rent = costs.storage_rent_per_q_per_day * d
    assumptions.append(
        f"Storage: ₹{costs.storage_rent_per_q_per_day}/q/day rent, "
        f"{loss*100:.0f}% loss over {d} days."
    )

    def hold_net(future_price: float) -> float:
        # Future freight and mandi percentage assumed unchanged from today.
        mandi_fee = future_price * (costs.mandi_charge_pct / 100.0)
        remaining_quantity = 1 - loss
        return (future_price * remaining_quantity - mandi_fee * remaining_quantity
                - rent - best.freight_per_q * remaining_quantity)

    hold_net_p50 = hold_net(forecast.p50)
    hold_net_p10 = hold_net(forecast.p10)
    gain_p50 = hold_net_p50 - best.net_per_q
    gain_p10 = hold_net_p10 - best.net_per_q

    # --- Branch 3: even the downside gains -> HOLD --------------------------
    if gain_p10 > 0:
        reasons.append(
            f"Even the downside (P10) price holds a gain of ₹{gain_p10:.0f}/q "
            f"over selling today at {best.mandi}."
        )
        return Recommendation(
            verdict=Verdict.HOLD, confidence=confidence,
            crop=crop, quantity_q=quantity_q,
            best_mandi=best.mandi, best_district=best.district,
            current_net_per_q=best.net_per_q,
            current_net_total=best.net_total,
            sell_quantity_q=0.0, hold_quantity_q=quantity_q,
            forecast=asdict(forecast),
            expected_hold_net_per_q=round(hold_net_p50, 2),
            hold_gain_per_q_p50=round(gain_p50, 2),
            hold_gain_per_q_p10=round(gain_p10, 2),
            mandi_comparison=comparison,
            reasons=reasons, assumptions=assumptions, limitations=limitations,
            recheck_in_days=min(3, d), as_of=as_of,
        )

    # --- Branch 4: P50 beats the buffer -> SPLIT, else SELL -----------------
    if gain_p50 > costs.risk_buffer_per_q:
        downside = max(best.net_per_q - hold_net_p10, 0.0)
        hold_frac = _split_hold_fraction(gain_p50, downside)
        hold_q = round(quantity_q * hold_frac)
        sell_q = quantity_q - hold_q
        reasons.append(
            f"Median (P50) gain of ₹{gain_p50:.0f}/q beats the risk buffer "
            f"(₹{costs.risk_buffer_per_q}/q), but the downside is real, so "
            f"sell {sell_q:g} q now and hold {hold_q:g} q."
        )
        return Recommendation(
            verdict=Verdict.SPLIT, confidence=confidence,
            crop=crop, quantity_q=quantity_q,
            best_mandi=best.mandi, best_district=best.district,
            current_net_per_q=best.net_per_q,
            current_net_total=best.net_total,
            sell_quantity_q=sell_q, hold_quantity_q=hold_q,
            forecast=asdict(forecast),
            expected_hold_net_per_q=round(hold_net_p50, 2),
            hold_gain_per_q_p50=round(gain_p50, 2),
            hold_gain_per_q_p10=round(gain_p10, 2),
            mandi_comparison=comparison,
            reasons=reasons, assumptions=assumptions, limitations=limitations,
            recheck_in_days=min(3, d), as_of=as_of,
        )

    reasons.append(
        f"Waiting doesn't beat the risk buffer (P50 gain ₹{gain_p50:.0f}/q ≤ "
        f"₹{costs.risk_buffer_per_q}/q). Sell today at {best.mandi}."
    )
    return Recommendation(
        verdict=Verdict.SELL, confidence=confidence,
        crop=crop, quantity_q=quantity_q,
        best_mandi=best.mandi, best_district=best.district,
        current_net_per_q=best.net_per_q,
        current_net_total=best.net_total,
        sell_quantity_q=quantity_q, hold_quantity_q=0.0,
        forecast=asdict(forecast),
        expected_hold_net_per_q=round(hold_net_p50, 2),
        hold_gain_per_q_p50=round(gain_p50, 2),
        hold_gain_per_q_p10=round(gain_p10, 2),
        mandi_comparison=comparison,
        reasons=reasons, assumptions=assumptions, limitations=limitations,
        as_of=as_of,
    )
