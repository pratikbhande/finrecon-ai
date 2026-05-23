import json
from fastapi import APIRouter

from db.database import get_db

router = APIRouter()


@router.get("")
async def list_traces(limit: int = 50, offset: int = 0) -> dict:
    db = await get_db()
    cursor = await db.execute(
        "SELECT * FROM traces ORDER BY created_at DESC LIMIT ? OFFSET ?",
        (limit, offset),
    )
    rows = await cursor.fetchall()
    count_cursor = await db.execute("SELECT COUNT(*) FROM traces")
    total = (await count_cursor.fetchone())[0]
    return {"traces": [dict(r) for r in rows], "total": total}


@router.get("/{trace_id}")
async def get_trace(trace_id: str) -> dict:
    db = await get_db()
    cursor = await db.execute("SELECT * FROM traces WHERE trace_id = ?", (trace_id,))
    trace = await cursor.fetchone()
    if not trace:
        return {"error": "Trace not found"}

    steps_cursor = await db.execute(
        "SELECT * FROM trace_steps WHERE trace_id = ? ORDER BY step_number", (trace_id,)
    )
    steps = await steps_cursor.fetchall()

    hitl_cursor = await db.execute(
        "SELECT * FROM hitl_decisions WHERE trace_id = ?", (trace_id,)
    )
    hitl = await hitl_cursor.fetchall()

    trace_dict = dict(trace)
    trace_dict["steps"] = []
    for s in steps:
        step = dict(s)
        for json_field in ("tool_calls", "result", "pii_fields_redacted"):
            if step.get(json_field) and isinstance(step[json_field], str):
                try:
                    step[json_field] = json.loads(step[json_field])
                except json.JSONDecodeError:
                    pass
        trace_dict["steps"].append(step)

    trace_dict["hitl_decisions"] = [dict(h) for h in hitl]

    if trace_dict.get("exception_data") and isinstance(trace_dict["exception_data"], str):
        try:
            trace_dict["exception_data"] = json.loads(trace_dict["exception_data"])
        except json.JSONDecodeError:
            pass

    return trace_dict
