import json

from fastapi import APIRouter, Query

from ..config import DATA_DIR, get_settings
from ..services.mandi_data import nearby_quotes, resolve_crop
from ..services.recommendation import CostAssumptions, compute_mandi_net

router = APIRouter(prefix="/api/mandi", tags=["mandi"])


@router.get("/crops")
def crops() -> dict:
    data = json.loads((DATA_DIR / "crops.json").read_text(encoding="utf-8"))
    return {"crops": [
        {"key": c["key"], "en": c["en"], "hi": c["hi"]} for c in data["crops"]
    ]}


@router.get("/prices")
def prices(
    crop: str = Query(..., description="crop key or alias (e.g. potato / आलू)"),
    village: str = Query("", description="farmer district/village"),
    limit: int = Query(3, ge=1, le=10),
    quantity_quintal: float = Query(1.0, gt=0, le=100000),
) -> dict:
    c = resolve_crop(crop)
    if not c:
        return {"status": "unknown_crop", "crop": crop, "quotes": []}
    quotes, source = nearby_quotes(c["key"], village, limit=limit)
    settings = get_settings()
    costs = CostAssumptions(
        freight_rate_per_q_per_km=settings.freight_rate_per_q_per_km,
        mandi_charge_pct=settings.mandi_charge_pct,
        risk_buffer_per_q=settings.risk_buffer_per_q,
    )

    def as_price_row(q):
        net = compute_mandi_net(q, quantity_quintal, costs)
        return {
            "mandi": q.name, "district": q.district,
            "modal_price": q.modal_price, "min_price": q.min_price,
            "max_price": q.max_price, "price_date": q.price_date,
            "distance_km": q.distance_km,
            "distance_unknown": q.distance_km is None,
            "freight_per_q": net.freight_per_q,
            "mandi_charge_per_q": net.mandi_charge_per_q,
            "net_per_q": net.net_per_q, "net_total": net.net_total,
            "quantity_quintal": quantity_quintal,
        }

    return {
        "status": "ok",
        "crop": c["key"],
        "crop_label": c["hi"],
        "data_source": source,
        "is_demo_data": source == "sample-demo",
        "quantity_quintal": quantity_quintal,
        "cost_assumptions": {
            "freight_rate_per_q_per_km": costs.freight_rate_per_q_per_km,
            "mandi_charge_pct": costs.mandi_charge_pct,
        },
        "quotes": [as_price_row(q) for q in quotes],
    }
