from fastapi import APIRouter

from ..config import get_settings

router = APIRouter(tags=["health"])


@router.get("/api/health")
def health() -> dict:
    s = get_settings()
    return {
        "status": "ok",
        "app_env": s.app_env,
        "mode": {
            "sarvam": "live" if s.sarvam_enabled else "demo",
            "mandi_data": "agmarknet-configured" if s.agmarknet_enabled else "not-configured",
            "telegram": "live" if s.telegram_enabled else "not_configured",
        },
        "notes": (
            "Running with free/demo defaults. Set SARVAM_API_KEY and "
            "DATA_GOV_IN_API_KEY in .env to switch to live providers."
        ),
    }
