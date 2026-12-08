from fastapi import APIRouter, Query

from ..services.mandi_data import resolve_crop
from ..services.scheme import schemes_for

router = APIRouter(prefix="/api/schemes", tags=["schemes"])


@router.get("")
def schemes(
    crop: str = Query(..., description="crop key or alias"),
    district: str | None = Query(None),
    state: str = Query("Uttar Pradesh"),
) -> dict:
    c = resolve_crop(crop)
    key = c["key"] if c else crop
    return {"crop": key, **schemes_for(key, state, district)}
