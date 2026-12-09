from app.services import farmer_tools, mandi_data, season
from app.services.recommendation import MandiQuote


def test_latest_prices_falls_back_to_labelled_sample(monkeypatch):
    # Agmarknet down (empty) -> serve bundled sample, clearly labelled.
    monkeypatch.setattr(mandi_data, "_fetch_agmarknet", lambda ck: [])
    rows, source = mandi_data.latest_prices("potato")
    assert source == "sample-demo" and rows
    assert all(r["modal_price"] > 0 for r in rows)
    hist = mandi_data.price_history("potato", rows[0]["mandi"])
    assert len(hist) >= 20  # real 120-day sample history -> engine can forecast


def test_in_season_matches_up_arrival_window():
    assert season.in_season("paddy", 11) and not season.in_season("paddy", 6)
    assert season.in_season("onion", 12) and season.in_season("onion", 4)
    assert {c["key"] for c in season.crops_in_season(12)} == {"paddy", "onion"}
    assert {c["key"] for c in season.crops_in_season(4)} == {"wheat", "mustard", "onion"}


def _mock_market(monkeypatch, history):
    quotes = [
        MandiQuote("Barabanki", "Barabanki", 1000, 950, 1050, "2026-12-09", 5),
        MandiQuote("Lucknow", "Lucknow", 1020, 970, 1080, "2026-12-09", 30),
    ]
    monkeypatch.setattr(farmer_tools, "nearby_quotes",
                        lambda *a, **k: (quotes, "agmarknet-live"))
    monkeypatch.setattr(farmer_tools, "price_history", lambda *a, **k: history)


def test_board_filters_in_season_and_every_card_comes_from_engine(monkeypatch):
    _mock_market(monkeypatch, [1000] * 40)  # enough real history -> forecast path
    out = farmer_tools.mandi_board(mandi="Barabanki", month=12, quantity_q=10)

    assert out["status"] == "ok"
    assert {c["crop"] for c in out["cards"]} == {"paddy", "onion"}  # Dec season
    for card in out["cards"]:
        assert card["verdict"] in {"SELL", "HOLD", "SPLIT"}  # not INSUFFICIENT: history ok
        assert card["net_per_q"] is not None and card["best_mandi"]
        assert card["selected_in_area"] is True  # Barabanki is in the quotes
        assert card["reasons"]


def test_board_without_history_is_compare_only_but_still_decides(monkeypatch):
    _mock_market(monkeypatch, [])  # thin history -> engine degrades honestly
    out = farmer_tools.mandi_board(mandi="Barabanki", month=12, quantity_q=10)

    card = next(c for c in out["cards"] if c["crop"] == "paddy")
    assert card["verdict"] == "INSUFFICIENT_DATA"
    assert card["net_per_q"] is not None       # still compares mandis
    assert card["best_mandi"] == "Barabanki"   # nearer: freight beats Lucknow's higher modal
    assert card["reasons"]                       # explains the "why"


def test_board_handles_a_mandi_with_no_live_quote(monkeypatch):
    monkeypatch.setattr(farmer_tools, "nearby_quotes", lambda *a, **k: ([], "agmarknet-live"))
    monkeypatch.setattr(farmer_tools, "price_history", lambda *a, **k: [])
    out = farmer_tools.mandi_board(mandi="Barabanki", month=12, quantity_q=10)
    assert all(c["status"] == "no_market_data" and c["verdict"] is None
               for c in out["cards"])
