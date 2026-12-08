from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from ..database import get_db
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


class PoolGroupInput(BaseModel):
    crop: str = Field(min_length=1, max_length=80)
    mandi: str = Field(min_length=1, max_length=100)
    travel_date: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    participant_key: str = Field(min_length=32, max_length=64)


class PoolJoinInput(PoolGroupInput):
    quantity_q: float = Field(gt=0, le=100000)
    vehicle_cost: float = Field(gt=0, le=10000000)


class PoolSummaryInput(PoolGroupInput):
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


@router.post("/transport-pooling/join")
def join_transport_pool(req: PoolJoinInput, db: Session = Depends(get_db)) -> dict:
    try:
        return farmer_tools.join_transport_pool(
            db, crop_text=req.crop, mandi=req.mandi, travel_date=req.travel_date,
            quantity_q=req.quantity_q, participant_key=req.participant_key,
            vehicle_cost=req.vehicle_cost)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


@router.post("/transport-pooling/summary")
def pool_summary(req: PoolSummaryInput, db: Session = Depends(get_db)) -> dict:
    try:
        return farmer_tools.transport_pool_summary(
            db, crop_key=req.crop, mandi=req.mandi, travel_date=req.travel_date,
            participant_key=req.participant_key, vehicle_cost=req.vehicle_cost)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


@router.post("/transport-pooling/leave")
def leave_transport_pool(req: PoolGroupInput, db: Session = Depends(get_db)) -> dict:
    try:
        return farmer_tools.leave_transport_pool(
            db, crop_key=req.crop, mandi=req.mandi, travel_date=req.travel_date,
            participant_key=req.participant_key)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
