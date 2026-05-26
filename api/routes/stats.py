from collections import Counter

from fastapi import APIRouter

from config.settings import settings
from db.database import get_db

AGENT_MODEL_MAP = {
    "orchestrator": settings.classifier_model,
    "resolver": settings.resolver_model,
    "confidence": settings.resolver_model,
    "auditor": settings.resolver_model,
}

router = APIRouter()


@router.get("/summary")
async def get_summary() -> dict:
    db = await get_db()
    cursor = await db.execute("SELECT * FROM traces")
    traces = [dict(r) for r in await cursor.fetchall()]

    if not traces:
        return {"total_traces": 0, "auto_resolve_rate": 0, "human_review_rate": 0,
                "avg_confidence": 0, "avg_cost": 0, "status_distribution": {}, "action_distribution": {}}

    total = len(traces)
    statuses = Counter(t.get("final_status", "unknown") for t in traces)
    actions = Counter(t.get("final_action", "unknown") for t in traces)
    auto = statuses.get("auto_approved", 0)
    human = statuses.get("human_approved", 0) + statuses.get("human_overridden", 0)

    confidences = [t["final_confidence"] for t in traces if t.get("final_confidence") is not None]
    costs = [t["total_cost_usd"] for t in traces if t.get("total_cost_usd")]

    return {
        "total_traces": total,
        "auto_resolve_rate": round(auto / total, 3) if total else 0,
        "human_review_rate": round(human / total, 3) if total else 0,
        "avg_confidence": round(sum(confidences) / len(confidences), 3) if confidences else 0,
        "avg_cost": round(sum(costs) / len(costs), 4) if costs else 0,
        "total_cost": round(sum(costs), 4),
        "status_distribution": dict(statuses),
        "action_distribution": dict(actions),
    }


@router.get("/cost")
async def get_cost_dashboard() -> dict:
    db = await get_db()

    steps_cursor = await db.execute(
        "SELECT agent_name, SUM(input_tokens) as total_input, SUM(output_tokens) as total_output, "
        "SUM(cache_creation_tokens) as total_cache_creation, SUM(cache_read_tokens) as total_cache_read, "
        "COUNT(*) as call_count, AVG(latency_ms) as avg_latency "
        "FROM trace_steps WHERE model IS NOT NULL GROUP BY agent_name"
    )
    agent_stats = [dict(r) for r in await steps_cursor.fetchall()]

    traces_cursor = await db.execute(
        "SELECT total_input_tokens, total_output_tokens, total_cost_usd FROM traces"
    )
    traces = [dict(r) for r in await traces_cursor.fetchall()]

    total_input = sum(t["total_input_tokens"] for t in traces)
    total_output = sum(t["total_output_tokens"] for t in traces)
    total_cost = sum(t["total_cost_usd"] for t in traces)
    total_cache_creation = sum(a.get("total_cache_creation", 0) or 0 for a in agent_stats)
    total_cache_read = sum(a.get("total_cache_read", 0) or 0 for a in agent_stats)

    cache_hit_rate = 0.0
    if total_cache_creation + total_cache_read > 0:
        cache_hit_rate = total_cache_read / (total_cache_creation + total_cache_read)

    breakdown = {}
    cost_without_cache = 0.0
    for a in agent_stats:
        name = a.get("agent_name", "unknown")
        inp = a.get("total_input", 0) or 0
        out = a.get("total_output", 0) or 0
        cc = a.get("total_cache_creation", 0) or 0
        cr = a.get("total_cache_read", 0) or 0
        model = AGENT_MODEL_MAP.get(name, settings.resolver_model)
        agent_cost = settings.calculate_cost(model, inp, out, cc, cr)
        no_cache_cost = settings.calculate_cost(model, inp, out, 0, 0)
        cost_without_cache += no_cache_cost
        breakdown[name] = {
            "model": model,
            "input_tokens": inp,
            "output_tokens": out,
            "calls": a.get("call_count", 0) or 0,
            "avg_latency_ms": round(a.get("avg_latency", 0) or 0, 1),
            "cache_creation_tokens": cc,
            "cache_read_tokens": cr,
            "cost_usd": round(agent_cost, 6),
        }

    cache_savings = round(cost_without_cache - total_cost, 6) if cost_without_cache > total_cost else 0.0

    return {
        "total_tokens": total_input + total_output,
        "total_input_tokens": total_input,
        "total_output_tokens": total_output,
        "total_cost_usd": round(total_cost, 4),
        "total_calls": len(traces),
        "total_exceptions": len(traces),
        "avg_cost_per_exception": round(total_cost / len(traces), 4) if traces else 0,
        "cache_hit_rate": round(cache_hit_rate, 3),
        "cache_savings_usd": cache_savings,
        "agent_breakdown": breakdown,
    }
