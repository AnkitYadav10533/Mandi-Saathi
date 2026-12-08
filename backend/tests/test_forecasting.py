"""Unit tests for the quantile forecaster."""
import math

from app.services.forecasting import forecast_series


def test_quantiles_are_ordered_and_positive():
    # A noisy but roughly flat series.
    prices = [1000 + 20 * math.sin(i / 3) for i in range(120)]
    fc = forecast_series(prices, horizon_days=7)
    assert fc.p10 <= fc.p50 <= fc.p90
    assert fc.p10 > 0
    assert fc.history_days_available == 30
    assert fc.method in ("empirical-quantile", "empirical-quantile+lgbm-center")


def test_thin_history_low_coverage():
    fc = forecast_series([1000, 1010, 1005], horizon_days=7)
    # Not enough points for horizon ratios -> seasonal-naive, but coverage low.
    assert fc.coverage < 0.6
    assert fc.p10 <= fc.p50 <= fc.p90


def test_empty_series_is_safe():
    fc = forecast_series([], horizon_days=7)
    assert fc.p50 == 0
    assert fc.history_days_available == 0


def test_rising_series_p50_above_last_for_trend():
    prices = [900 + i * 2 for i in range(120)]  # steadily rising
    fc = forecast_series(prices, horizon_days=7)
    # With a clear uptrend the median horizon ratio should be >= 1.
    assert fc.p50 >= prices[-1] * 0.98


def test_forecast_can_anchor_historical_returns_to_current_market_price():
    fc = forecast_series([100.0] * 40, horizon_days=5, anchor_price=240.0)
    assert (fc.p10, fc.p50, fc.p90) == (240.0, 240.0, 240.0)
