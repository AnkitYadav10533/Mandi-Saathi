from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from ..services import farmer_tools

router = APIRouter(prefix="/api/tools", tags=["farmer tools"])


class MarketInput(BaseModel):
    crop: str = Field(min_length=1, max_length=80)
    location: str = Field(default="", max_length=80)
    quantity_q: float = Field(gt=0, le=100000)


class BuyerOfferInput(MarketInput):
    offer_per_q: float = Field(ge=0, le=1000000)


class StorageInput(MarketInput):
    days: int = Field(ge=3, le=7)
    rent_per_q_per_day: float = Field(ge=0, le=100000)
    spoilage_percent: float = Field(ge=0, le=100)


class TransportInput(BaseModel):
    our_quantity_q: float = Field(gt=0, le=100000)
    other_farmers: int = Field(ge=0, le=20)
    other_quantity_q: float = Field(ge=0, le=100000)
    vehicle_cost: float = Field(gt=0, le=10000000)


@router.post("/profit-simulator")
def profit_simulator(req: MarketInput) -> dict:
    return farmer_tools.profit_simulation(
        crop_text=req.crop, location=req.location, quantity_q=req.quantity_q)


@router.post("/buyer-offer")
def buyer_offer(req: BuyerOfferInput) -> dict:
    return farmer_tools.buyer_offer(
        crop_text=req.crop, location=req.location, quantity_q=req.quantity_q,
        offer_per_q=req.offer_per_q)


@router.post("/storage-optimizer")
def storage_optimizer(req: StorageInput) -> dict:
    return farmer_tools.storage_optimization(
        crop_text=req.crop, location=req.location, quantity_q=req.quantity_q,
        days=req.days, rent_per_q_per_day=req.rent_per_q_per_day,
        spoilage_percent=req.spoilage_percent)


@router.post("/transport-pooling")
def transport_pooling(req: TransportInput) -> dict:
    try:
        result = farmer_tools.estimate_transport_pool(
            our_quantity_q=req.our_quantity_q,
            other_farmers=req.other_farmers,
            other_quantity_q=req.other_quantity_q,
            vehicle_cost=req.vehicle_cost,
        )
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    return {"status": "estimate_only", **result,
            "note": "This estimates cost sharing; it does not match or contact farmers."}
