import json

from db.database import get_db


async def log_resolution(audit_entry: dict) -> dict:
    db = await get_db()
    await db.execute(
        """INSERT INTO audit_log (trace_id, exception_id, audit_id, summary, decision,
           risk_level, reviewer, ai_suggestion, human_decision, compliance_notes,
           model_version, prompt_version, tokens_used, cost_usd)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (
            audit_entry.get("trace_id", ""),
            audit_entry.get("exception_id", ""),
            audit_entry.get("audit_id", ""),
            audit_entry.get("summary", ""),
            audit_entry.get("decision", ""),
            audit_entry.get("risk_level", ""),
            audit_entry.get("reviewer", ""),
            json.dumps(audit_entry.get("ai_suggestion", {}), default=str),
            json.dumps(audit_entry.get("human_decision"), default=str),
            audit_entry.get("compliance_notes", ""),
            audit_entry.get("model_version", ""),
            audit_entry.get("prompt_version", ""),
            json.dumps(audit_entry.get("tokens_used", {}), default=str),
            audit_entry.get("cost_usd", 0.0),
        ),
    )
    await db.commit()
    return {"status": "logged"}


async def fetch_audit_trail(exception_id: str) -> list[dict]:
    db = await get_db()
    cursor = await db.execute(
        "SELECT * FROM audit_log WHERE exception_id = ? ORDER BY created_at DESC",
        (exception_id,),
    )
    rows = await cursor.fetchall()
    return [dict(row) for row in rows]
