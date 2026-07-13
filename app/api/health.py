from fastapi import APIRouter

from app.config import RANK_LABELS

router = APIRouter(tags=["health"])


@router.get("/health")
def health():
    return {"status": "ok", "ranks": RANK_LABELS}
