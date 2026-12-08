"""Unit tests for the Sell/Hold/Split/Insufficient-data engine."""
from app.services.recommendation import (
    CostAssumptions, Forecast, MandiQuote, Verdict, compute_mandi_net, recommend,
)

COSTS = CostAssumptions(
    freight_rate_per_q_per_km=1.0,
    mandi_charge_pct=2.0,
    risk_buffer_per_q=10.0,
    storage_rent_per_q_per_day=1.0,
    storage_loss_frac=0.01,
    min_history_coverage=0.6,
)


def q(name, modal, dist, date="2026-11-15", district="D"):
    return MandiQuote(name=name, district=district, modal_price=modal,
                      min_price=modal - 30, max_price=modal + 30,
                      price_date=date, distance_km=dist)


def good_forecast(p10, p50, p90):
    return Forecast(horizon_days=7, p10=p10, p50=p50, p90=p90,
                    history_days_available=28, history_window=30)


def test_mandi_net_subtracts_freight_and_charges():
    net = compute_mandi_net(q("Lucknow", 1000, 40), 100, COSTS)
    # freight = 40*1.0 = 40/q ; charge = 1000*2% = 20/q ; net = 940/q
    assert net.freight_per_q == 40.0
    assert net.mandi_charge_per_q == 20.0
    assert net.net_per_q == 940.0
    assert net.net_total == 94000.0


def test_insufficient_data_when_history_thin():
    thin = Forecast(horizon_days=7, p10=950, p50=1000, p90=1050,
                    history_days_available=5, history_window=30)  # coverage 0.17
    rec = recommend(crop="potato", quantity_q=120,
                    quotes=[q("Lucknow", 1010, 30), q("Barabanki", 920, 5)],
                    costs=COSTS, forecast=thin, can_store=True)
    assert rec.verdict is Verdict.INSUFFICIENT_DATA
    assert rec.best_mandi == "Lucknow"          # still gives the best net today
    assert rec.mandi_comparison                 # and the comparison
    assert rec.sell_quantity_q == 0


def test_sell_when_cannot_store():
    rec = recommend(crop="potato", quantity_q=120,
                    quotes=[q("Lucknow", 1010, 30), q("Barabanki", 920, 5)],
                    costs=COSTS, forecast=good_forecast(980, 1000, 1030),
                    can_store=False)
    assert rec.verdict is Verdict.SELL
    assert rec.sell_quantity_q == 120
    assert rec.hold_quantity_q == 0


def test_hold_when_even_downside_gains():
    # Prices rising: even P10 future net beats selling today.
    rec = recommend(crop="potato", quantity_q=120,
                    quotes=[q("Lucknow", 1000, 10)],
                    costs=COSTS, forecast=good_forecast(1100, 1150, 1200),
                    can_store=True)
    assert rec.verdict is Verdict.HOLD
    assert rec.hold_quantity_q == 120
    assert rec.recheck_in_days is not None


def test_sell_when_hold_does_not_beat_buffer():
    # Flat/slightly up but not enough to beat rent + buffer.
    rec = recommend(crop="potato", quantity_q=120,
                    quotes=[q("Lucknow", 1000, 10)],
                    costs=COSTS, forecast=good_forecast(980, 1005, 1030),
                    can_store=True)
    assert rec.verdict is Verdict.SELL


def test_split_when_p50_beats_buffer_but_downside_real():
    # Upside present (P50 well above today) but P10 downside below today's net.
    rec = recommend(crop="potato", quantity_q=120,
                    quotes=[q("Lucknow", 1000, 10)],
                    costs=COSTS, forecast=good_forecast(960, 1060, 1160),
                    can_store=True)
    assert rec.verdict is Verdict.SPLIT
    assert rec.sell_quantity_q + rec.hold_quantity_q == 120
    assert 0 < rec.hold_quantity_q < 120


def test_no_quotes_is_insufficient_data():
    rec = recommend(crop="potato", quantity_q=120, quotes=[], costs=COSTS,
                    forecast=good_forecast(1,1,1), can_store=True)
    assert rec.verdict is Verdict.INSUFFICIENT_DATA
    assert rec.best_mandi is None
