import json
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter

from anthropic import AsyncAnthropic

from db.database import get_db
from evaluation.evaluator import Evaluator

router = APIRouter()


@router.post("/run")
async def run_evaluation(prompt_version: str = "default") -> dict:
    client = AsyncAnthropic()
    evaluator = Evaluator(client, runs_per_version=1)

    run_id = f"eval_{uuid.uuid4().hex[:8]}"
    started_at = datetime.now(timezone.utc).isoformat()

    report = await evaluator.run_single_version(prompt_version)

    completed_at = datetime.now(timezone.utc).isoformat()

    db = await get_db()
    await db.execute(
        """INSERT INTO eval_runs (run_id, prompt_version, started_at, completed_at,
           total_exceptions, accuracy, precision_score, recall_score, f1,
           avg_confidence, total_cost_usd, results)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (run_id, prompt_version, started_at, completed_at,
         report["total_exceptions"], report["accuracy"], report.get("precision", 0),
         report.get("recall", 0), report.get("f1", 0),
         report["avg_confidence"], report["total_cost"],
         json.dumps(report["results"], default=str)),
    )
    await db.commit()

    return {"run_id": run_id, **report}


@router.get("/results")
async def get_eval_results() -> list[dict]:
    db = await get_db()
    cursor = await db.execute("SELECT * FROM eval_runs ORDER BY created_at DESC")
    rows = await cursor.fetchall()
    results = []
    for r in rows:
        d = dict(r)
        if d.get("results") and isinstance(d["results"], str):
            try:
                d["results"] = json.loads(d["results"])
            except json.JSONDecodeError:
                pass
        results.append(d)
    return results
