import json
from fastapi import APIRouter

from db.database import get_db

router = APIRouter()


@router.get("")
async def list_audit_entries(limit: int = 50, risk_level: str | None = None,
                              reviewer: str | None = None) -> list[dict]:
    db = await get_db()
    query = "SELECT * FROM audit_log WHERE 1=1"
    params: list = []

    if risk_level:
        query += " AND risk_level = ?"
        params.append(risk_level)
    if reviewer:
        query += " AND reviewer = ?"
        params.append(reviewer)

    query += " ORDER BY created_at DESC LIMIT ?"
    params.append(limit)

    cursor = await db.execute(query, params)
    rows = await cursor.fetchall()
    results = []
    for r in rows:
        d = dict(r)
        for field in ("ai_suggestion", "human_decision", "tokens_used"):
            if d.get(field) and isinstance(d[field], str):
                try:
                    d[field] = json.loads(d[field])
                except json.JSONDecodeError:
                    pass
        results.append(d)
    return results


@router.get("/{exception_id}")
async def get_audit_trail(exception_id: str) -> list[dict]:
    db = await get_db()
    cursor = await db.execute(
        "SELECT * FROM audit_log WHERE exception_id = ? ORDER BY created_at DESC",
        (exception_id,),
    )
    rows = await cursor.fetchall()
    results = []
    for r in rows:
        d = dict(r)
        for field in ("ai_suggestion", "human_decision", "tokens_used"):
            if d.get(field) and isinstance(d[field], str):
                try:
                    d[field] = json.loads(d[field])
                except json.JSONDecodeError:
                    pass
        results.append(d)
    return results
