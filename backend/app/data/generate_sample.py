"""Generate deterministic SAMPLE mandi price history.

Output: sample_history.csv  (date, crop, mandi, district, min_price, modal_price, max_price)

This is demo/illustrative data ONLY, never live prices. It is seeded so the
build is reproducible. Run from anywhere:

    python backend/app/data/generate_sample.py
"""
import csv
import json
import math
import random
from datetime import date, timedelta
from pathlib import Path

HERE = Path(__file__).resolve().parent
END_DATE = date(2026, 11, 15)   # matches the deck's "as of" date
DAYS = 120
SEED = 20261115


def main() -> None:
    rng = random.Random(SEED)
    crops = json.loads((HERE / "crops.json").read_text(encoding="utf-8"))["crops"]
    mandis = json.loads((HERE / "mandi_locations.json").read_text(encoding="utf-8"))["mandis"]

    rows = []
    for crop in crops:
        base = crop["base_price"]
        amp = crop["seasonal_amp"]
        peak = crop["peak_month"]
        # Each mandi gets a small persistent price offset (local market level).
        mandi_offset = {m["name"]: rng.uniform(-0.05, 0.05) for m in mandis}
        for m in mandis:
            price = base * (1 + mandi_offset[m["name"]])
            for i in range(DAYS):
                d = END_DATE - timedelta(days=DAYS - 1 - i)
                # Seasonal term (annual cycle, peak at harvest month).
                month_angle = 2 * math.pi * ((d.month - peak) / 12.0)
                seasonal = 1 + amp * math.cos(month_angle)
                # Mean-reverting random walk around the seasonal level.
                target = base * (1 + mandi_offset[m["name"]]) * seasonal
                price += 0.15 * (target - price) + rng.gauss(0, base * 0.012)
                price = max(price, base * 0.5)
                modal = round(price / 10) * 10
                lo = round(modal * rng.uniform(0.92, 0.97) / 10) * 10
                hi = round(modal * rng.uniform(1.03, 1.08) / 10) * 10
                rows.append([
                    d.isoformat(), crop["key"], m["name"], m["district"],
                    int(lo), int(modal), int(hi),
                ])

    out = HERE / "sample_history.csv"
    with out.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["date", "crop", "mandi", "district", "min_price", "modal_price", "max_price"])
        w.writerows(rows)
    print(f"Wrote {len(rows)} rows -> {out}")


if __name__ == "__main__":
    main()
