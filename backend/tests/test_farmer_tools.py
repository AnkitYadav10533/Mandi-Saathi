import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.database import Base
from app.services.farmer_tools import (
    break_even_mandi_price,
    compare_buyer_offer,
    estimate_transport_pool,
    join_transport_pool,
    leave_transport_pool,
    profit_simulation,
    storage_optimization,
    transport_pool_summary,
)
from app.services import farmer_tools
from app.services.recommendation import CostAssumptions, MandiQuote


def test_offer_bands_use_best_mandi_net_and_risk_buffer():
    assert compare_buyer_offer(offer_per_q=105, best_mandi_net_per_q=100,
                               risk_buffer_per_q=10)["decision"] == "ACCEPT"
    assert compare_buyer_offer(offer_per_q=94, best_mandi_net_per_q=100,
                               risk_buffer_per_q=10)["decision"] == "NEGOTIATE"
    assert compare_buyer_offer(offer_per_q=89, best_mandi_net_per_q=100,
                               risk_buffer_per_q=10)["decision"] == "REJECT"


def test_storage_break_even_includes_rent_spoilage_and_mandi_charge():
    value = break_even_mandi_price(
        current_net_per_q=900, rent_per_q_per_day=2, horizon_days=5,
        spoilage_fraction=0.02, mandi_charge_fraction=0.025, freight_per_q=20,
    )
    assert value == pytest.approx(972.89, abs=0.01)


def test_pool_costs_reconcile_and_zero_other_quantity_is_solo():
    pool = estimate_transport_pool(
        our_quantity_q=20, other_farmers=2, other_quantity_q=40, vehicle_cost=6000,
    )
    assert pool["pooled_total_cost"] == pytest.approx(6000)
    assert pool["our_pooled_cost"] == pytest.approx(2000)
    assert pool["our_savings"] == pytest.approx(4000)
    assert pool["shares_total"] == pytest.approx(6000)
    solo = estimate_transport_pool(
        our_quantity_q=20, other_farmers=0, other_quantity_q=0, vehicle_cost=6000,
    )
    assert solo["our_savings"] == 0


def _market(monkeypatch, history):
    quote = MandiQuote("Test Mandi", "Test district", 1000, 950, 1050,
                       "2026-12-09", 10)
    costs = CostAssumptions(freight_rate_per_q_per_km=1,
                            mandi_charge_pct=2.5, risk_buffer_per_q=10)
    monkeypatch.setattr(farmer_tools, "_market", lambda *a, **k: (
        {"key": "potato", "hi": "आलू"}, [quote], "sample-demo", costs))
    monkeypatch.setattr(farmer_tools, "price_history", lambda *a, **k: history)


def test_profit_simulator_returns_today_and_three_deterministic_horizons(monkeypatch):
    _market(monkeypatch, [1000] * 40)
    result = profit_simulation(crop_text="potato", location="Test", quantity_q=10)
    assert result["status"] == "ok"
    assert result["today"]["net_realization"] == pytest.approx(9650)
    assert [s["days"] for s in result["scenarios"]] == [3, 5, 7]
    assert all(s["supported"] for s in result["scenarios"])
    assert result["scenarios"][0]["holding_costs"]["net_realization"] == pytest.approx(
        result["scenarios"][0]["expected_hold_net_total"])


def test_storage_without_price_history_does_not_show_a_forecast(monkeypatch):
    _market(monkeypatch, [])
    result = storage_optimization(
        crop_text="potato", location="Test", quantity_q=10, days=5,
        rent_per_q_per_day=2, spoilage_percent=2)
    assert result["forecast"] is None
    assert result["expected_hold_net_total"] is None
    assert result["break_even_mandi_price_per_q"] is not None
    assert result["recommendation"]["verdict"] == "INSUFFICIENT_DATA"


def test_pooling_requires_count_and_other_quantity_to_match():
    with pytest.raises(ValueError):
        estimate_transport_pool(
            our_quantity_q=10, other_farmers=0, other_quantity_q=5, vehicle_cost=1000)


def test_transport_pool_matches_by_crop_mandi_date_and_can_leave():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False},
                           poolclass=StaticPool)
    Base.metadata.create_all(engine)
    try:
        with Session(engine) as db:
            a = join_transport_pool(
                db, crop_text="potato", mandi="Lucknow", travel_date="2099-01-02",
                quantity_q=20, participant_key="a" * 36, vehicle_cost=6000)
            assert a["status"] == "waiting_for_farmers"
            b = join_transport_pool(
                db, crop_text="आलू", mandi=" lucknow ", travel_date="2099-01-02",
                quantity_q=40, participant_key="b" * 36, vehicle_cost=6000)
            assert b["status"] == "matched"
            assert b["participants"] == 2
            assert b["total_quantity_q"] == pytest.approx(60)
            assert b["our_pooled_cost"] == pytest.approx(4000)
            refreshed = transport_pool_summary(
                db, crop_key="potato", mandi="Lucknow", travel_date="2099-01-02",
                participant_key="a" * 36, vehicle_cost=6000)
            assert refreshed["our_pooled_cost"] == pytest.approx(2000)
            assert leave_transport_pool(
                db, crop_key="potato", mandi="Lucknow", travel_date="2099-01-02",
                participant_key="b" * 36)["status"] == "left"
            assert transport_pool_summary(
                db, crop_key="potato", mandi="Lucknow", travel_date="2099-01-02",
                participant_key="a" * 36, vehicle_cost=6000)["participants"] == 1
    finally:
        Base.metadata.drop_all(engine)
        engine.dispose()
