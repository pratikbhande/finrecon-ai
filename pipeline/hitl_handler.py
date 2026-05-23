import asyncio
import json
import logging
import time

from config.settings import settings

logger = logging.getLogger(__name__)


class HITLHandler:
    def __init__(self) -> None:
        self._pending_reviews: dict[str, asyncio.Future] = {}

    def route(self, exception: dict, resolution: dict) -> str:
        confidence = resolution.get("confidence_score", 0.0)
        amount = max(
            exception.get("invoice_amount", 0),
            exception.get("payment_amount", 0),
        )

        if (
            confidence >= settings.hitl_auto_approve_threshold
            and amount < settings.hitl_auto_approve_max_amount
            and not resolution.get("requires_human_review", False)
        ):
            return "auto_approved"

        return "pending_review"

    async def request_review(self, trace_id: str, exception: dict, resolution: dict,
                             confidence_breakdown: dict, send_fn) -> dict:
        review_payload = {
            "type": "hitl_review_required",
            "trace_id": trace_id,
            "exception": exception,
            "ai_suggestion": {
                "action": resolution.get("action"),
                "confidence_score": resolution.get("confidence_score"),
                "reasoning": resolution.get("reasoning"),
                "evidence": resolution.get("evidence", []),
                "suggested_adjustment": resolution.get("suggested_adjustment"),
            },
            "confidence_breakdown": confidence_breakdown,
        }

        loop = asyncio.get_event_loop()
        future = loop.create_future()
        self._pending_reviews[trace_id] = future

        await send_fn(review_payload)

        start_time = time.time()
        try:
            decision = await asyncio.wait_for(future, timeout=300)
        except asyncio.TimeoutError:
            decision = {
                "decision": "escalated",
                "action": "escalate",
                "notes": "HITL review timed out after 5 minutes",
                "reviewer_name": "system_timeout",
            }
        finally:
            self._pending_reviews.pop(trace_id, None)

        decision["response_time_ms"] = int((time.time() - start_time) * 1000)
        return decision

    def submit_decision(self, trace_id: str, decision: dict) -> bool:
        future = self._pending_reviews.get(trace_id)
        if future and not future.done():
            future.set_result(decision)
            return True
        return False
