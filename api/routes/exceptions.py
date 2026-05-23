import json
from pathlib import Path

from fastapi import APIRouter

router = APIRouter()


@router.get("/samples")
async def get_sample_exceptions() -> list[dict]:
    path = Path(__file__).parent.parent.parent / "data" / "exceptions" / "sample_exceptions.json"
    with open(path) as f:
        return json.load(f)
