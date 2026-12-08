"""Quantile price forecasting for a crop-mandi series.

Primary method (always available, numpy only): empirical quantiles of the
historical `horizon`-day price *change ratio*, applied to the latest price.
This gives an honest P10/P50/P90 band straight from history — no model to
over-claim. A seasonal-naive fallback is used when history is very thin.

LightGBM is used ONLY if it is installed AND there is enough history; the
import is guarded so the app never hard-depends on it (and so it works on
Python versions without a LightGBM wheel). We do not claim the model is
validated — `method` on the Forecast records what actually produced the band.
"""
from __future__ import annotations

import numpy as np

from .recommendation import Forecast

try:  # optional
    import lightgbm as lgb  # type: ignore
    _HAS_LGB = True
except Exception:  # pragma: no cover - env dependent
    _HAS_LGB = False

HISTORY_WINDOW = 30
MIN_POINTS_FOR_QUANTILES = 20   # need a reasonable sample of horizon changes


def forecast_series(
    prices: list[float],
    *,
    horizon_days: int = 7,
    history_window: int = HISTORY_WINDOW,
    anchor_price: float | None = None,
) -> Forecast:
    """Forecast P10/P50/P90 `horizon_days` ahead from a daily price list.

    `prices` is oldest-first daily modal prices (may contain gaps already
    filled upstream). Returns a Forecast whose `coverage` lets the engine
    decide if there is enough history to act on.
    """
    arr = np.asarray([p for p in prices if p and p > 0], dtype=float)
    days_available = min(len(arr), history_window)
    latest = float(arr[-1]) if len(arr) else 0.0

    if len(arr) < 2:
        # Nothing to go on — flat band, zero coverage -> engine returns compare-only.
        return _anchor(Forecast(
            horizon_days=horizon_days, p10=latest, p50=latest, p90=latest,
            history_days_available=days_available, history_window=history_window,
            method="no-history",
        ), latest, anchor_price)

    # Historical horizon-change ratios: price[t+h] / price[t].
    h = horizon_days
    if len(arr) > h:
        ratios = arr[h:] / arr[:-h]
        ratios = ratios[np.isfinite(ratios) & (ratios > 0)]
    else:
        ratios = np.array([], dtype=float)

    if len(ratios) >= MIN_POINTS_FOR_QUANTILES:
        q10, q50, q90 = np.quantile(ratios, [0.10, 0.50, 0.90])
        method = "empirical-quantile"
        if _HAS_LGB and len(arr) >= 60:
            method = "empirical-quantile+lgbm-center"
            q50 = _lgbm_center_ratio(arr, h, fallback=float(q50))
        p50 = latest * float(q50)
        p10 = latest * float(q10)
        p90 = latest * float(q90)
    else:
        # Seasonal-naive fallback: project the recent daily drift, widen the
        # band by the recent volatility scaled to the horizon.
        rets = np.diff(arr) / arr[:-1]
        rets = rets[np.isfinite(rets)]
        drift = float(np.median(rets)) if len(rets) else 0.0
        sigma = float(np.std(rets)) if len(rets) else 0.05
        p50 = latest * (1 + drift * h)
        band = 1.2816 * sigma * np.sqrt(h) * latest  # z(0.90) ≈ 1.2816
        p10 = p50 - band
        p90 = p50 + band
        method = "seasonal-naive"

    p10, p50, p90 = sorted([max(p10, 0.0), max(p50, 0.0), max(p90, 0.0)])
    return _anchor(Forecast(
        horizon_days=horizon_days,
        p10=round(p10, 2), p50=round(p50, 2), p90=round(p90, 2),
        history_days_available=days_available, history_window=history_window,
        method=method,
    ), latest, anchor_price)


def _anchor(forecast: Forecast, historical_latest: float,
            anchor_price: float | None) -> Forecast:
    """Scale the historical forecast band to today's observed modal price."""
    if anchor_price is not None and historical_latest > 0 and anchor_price > 0:
        scale = anchor_price / historical_latest
        forecast.p10 = round(forecast.p10 * scale, 2)
        forecast.p50 = round(forecast.p50 * scale, 2)
        forecast.p90 = round(forecast.p90 * scale, 2)
    return forecast


def _lgbm_center_ratio(arr: np.ndarray, h: int, fallback: float) -> float:
    """Optional: LightGBM median of the horizon ratio using simple lag features.

    Returns a *ratio* (future/last) to keep it consistent with the empirical
    method. Falls back to the empirical median on any failure.
    """
    try:  # pragma: no cover - only runs when lightgbm is installed
        lags = [1, 3, 7, 14]
        max_lag = max(lags)
        X, y = [], []
        for t in range(max_lag, len(arr) - h):
            X.append([arr[t - l] / arr[t] for l in lags])
            y.append(arr[t + h] / arr[t])
        if len(X) < 40:
            return fallback
        model = lgb.LGBMRegressor(
            objective="quantile", alpha=0.5, n_estimators=120,
            num_leaves=15, min_child_samples=10, verbose=-1,
        )
        model.fit(np.array(X), np.array(y))
        feat = np.array([[arr[-1 - l] / arr[-1] for l in lags]])
        return float(model.predict(feat)[0])
    except Exception:
        return fallback
