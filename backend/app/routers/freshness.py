from __future__ import annotations

from io import BytesIO

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from PIL import Image, ImageOps, UnidentifiedImageError

from ..services.freshness import analyze
from ..services.mandi_data import resolve_crop

router = APIRouter(prefix="/api/freshness", tags=["freshness"])
MAX_UPLOAD_BYTES = 8 * 1024 * 1024
MAX_PIXELS = 20_000_000
_CROPS = {"potato", "onion", "tomato", "wheat", "paddy", "mustard"}


@router.post("/analyze")
async def analyze_photo(
    file: UploadFile = File(...),
    consent: bool = Form(False),
    crop: str = Form("", max_length=80),
    location: str = Form("", max_length=80),
    quantity_q: float = Form(1.0, gt=0, le=100000),
    days_since_harvest: int | None = Form(None, ge=0, le=365),
    temperature_c: float | None = Form(None, ge=-20, le=80),
    humidity_pct: float | None = Form(None, ge=0, le=100),
    onion_type: str = Form(""),
    potato_type: str = Form(""),
    storage_condition: str = Form("ambient"),
    language_code: str = Form("hi-IN"),
) -> dict:
    if not consent:
        raise HTTPException(400, "Consent is required to send this photo to Sarvam AI for analysis.")
    if language_code not in {"hi-IN", "en-IN"}:
        raise HTTPException(422, "Unsupported language.")
    if onion_type not in {"", "mild", "pungent"}:
        raise HTTPException(422, "Choose a supported onion type.")
    if potato_type not in {"", "early", "other"}:
        raise HTTPException(422, "Choose a supported potato type.")
    if storage_condition not in {"ambient", "cool_ventilated", "cold_store"}:
        raise HTTPException(422, "Choose a supported storage type.")
    crop_hint = None
    if crop.strip():
        resolved = resolve_crop(crop.strip())
        crop_hint = resolved["key"] if resolved else crop.strip().lower()
        if crop_hint not in _CROPS:
            raise HTTPException(422, "Choose potato, onion, tomato, wheat, paddy, or mustard.")

    raw = await file.read(MAX_UPLOAD_BYTES + 1)
    await file.close()
    if not raw or len(raw) > MAX_UPLOAD_BYTES:
        raise HTTPException(413, "Choose an image smaller than 8 MB.")
    try:
        with Image.open(BytesIO(raw)) as image:
            if image.format not in {"JPEG", "PNG", "WEBP"}:
                raise HTTPException(415, "Upload a JPG, PNG, or WebP photo.")
            if image.width * image.height > MAX_PIXELS:
                raise HTTPException(413, "This image is too large. Choose a smaller photo.")
            image.load()
            clean = ImageOps.exif_transpose(image).convert("RGB")
            clean.thumbnail((1600, 1600))
            output = BytesIO()
            clean.save(output, format="JPEG", quality=86, optimize=True)
            image_bytes = output.getvalue()
    except HTTPException:
        raise
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError):
        raise HTTPException(415, "That photo could not be opened. Try another image.") from None

    return analyze(
        image_bytes, crop_hint=crop_hint, location=location.strip(),
        quantity_q=quantity_q, language_code=language_code,
        onion_type=onion_type or None, potato_type=potato_type or None,
        days_since_harvest=days_since_harvest,
        storage_condition=storage_condition,
        temperature_c=temperature_c, humidity_pct=humidity_pct,
    )
