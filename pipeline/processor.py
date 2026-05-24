import json
import logging

import anthropic

from agents.orchestrator_agent import OrchestratorAgent
from agents.resolver_agent import ResolverAgent
from agents.confidence_agent import ConfidenceAgent
from agents.auditor_agent import AuditorAgent
from config.settings import settings
from db.database import get_db
from pipeline.hitl_handler import HITLHandler
from pipeline.trace_collector import TraceCollector
from tools.audit_tools import log_resolution

logger = logging.getLogger(__name__)


class ExceptionProcessor:
    def __init__(
        self,
        client: anthropic.AsyncAnthropic,
        prompt_version: str = "v1",
        hitl_handler: HITLHandler | None = None,
        send_fn=None,
    ) -> None:
        self.client = client
        self.prompt_version = prompt_version
        self.orchestrator = OrchestratorAgent(client, prompt_version)
        self.resolver = ResolverAgent(client, prompt_version)
        self.confidence_agent = ConfidenceAgent(client, prompt_version)
        self.auditor = AuditorAgent(client, prompt_version)
        self.hitl = hitl_handler or HITLHandler()
        self.send_fn = send_fn

    async def _send(self, data: dict) -> None:
        if self.send_fn:
            await self.send_fn(data)

    async def process(self, exception: dict) -> dict:
        trace = TraceCollector(exception["id"], exception, self.prompt_version)

        # Step 1: Classify
        await self._send({"type": "pipeline_step", "status": "active", "trace_id": trace.trace_id, "step": 1, "agent": "orchestrator"})
        trace.start_step(1, "orchestrator", self.orchestrator.model)

        try:
            classification = await self.orchestrator.run(exception)
        except Exception as e:
            classification = {"category": "amount_mismatch", "tokens": {"input": 0, "output": 0},
                              "cache_creation_tokens": 0, "cache_read_tokens": 0, "request_id": "", "is_fallback": True}
            trace.record_error(str(e), is_fallback=True, fallback_reason="Defaulted to amount_mismatch")

        logger.info("[orchestrator] exception=%s category=%s tokens_in=%d tokens_out=%d fallback=%s",
                     exception["id"], classification["category"],
                     classification["tokens"]["input"], classification["tokens"]["output"],
                     classification.get("is_fallback", False))

        exception["type"] = classification["category"]
        trace.record_tokens(classification["tokens"]["input"], classification["tokens"]["output"],
                            classification.get("cache_creation_tokens", 0), classification.get("cache_read_tokens", 0))
        trace.record_request_id(classification.get("request_id", ""))
        trace.record_result({"category": classification["category"]})
        if classification.get("is_fallback"):
            trace.record_error("API unavailable", is_fallback=True, fallback_reason="Defaulted to amount_mismatch")
        trace.end_step()
        await self._send({"type": "pipeline_step", "status": "completed", "trace_id": trace.trace_id, "step": 1,
                          "result": {"category": classification["category"]}})

        # Step 2: Resolve
        await self._send({"type": "pipeline_step", "status": "active", "trace_id": trace.trace_id, "step": 2, "agent": "resolver"})
        trace.start_step(2, "resolver", self.resolver.model)

        try:
            raw_resolution = await self.resolver.run(exception)
        except Exception as e:
            logger.error("Resolver failed: %s", e)
            raw_resolution = {
                "exception_id": exception["id"], "action": "escalate",
                "reasoning": f"Resolver agent failed: {e}", "confidence_score": 0.0,
                "evidence": [], "requires_human_review": True,
                "tools_consulted": [], "tool_call_records": [], "total_tokens": {"input": 0, "output": 0},
                "cache_creation_tokens": 0, "cache_read_tokens": 0,
                "agent_rounds": 0, "request_id": "", "thinking_text": "", "pii_fields_redacted": [],
            }
            trace.record_error(str(e), is_fallback=True, fallback_reason="Auto-escalated due to resolver failure")

        trace.record_tokens(raw_resolution.get("total_tokens", {}).get("input", 0),
                            raw_resolution.get("total_tokens", {}).get("output", 0),
                            raw_resolution.get("cache_creation_tokens", 0),
                            raw_resolution.get("cache_read_tokens", 0))
        trace.record_request_id(raw_resolution.get("request_id", ""))
        if raw_resolution.get("thinking_text"):
            trace.record_thinking(raw_resolution["thinking_text"])
        for tc in raw_resolution.get("tool_call_records", []):
            trace.record_tool_call(tc["tool"], tc["input"], tc["output"], tc.get("latency_ms", 0))
        trace.record_pii_redacted(raw_resolution.get("pii_fields_redacted", []))
        trace.record_result({
            "action": raw_resolution.get("action"),
            "confidence_score": raw_resolution.get("confidence_score"),
            "reasoning": raw_resolution.get("reasoning"),
            "evidence": raw_resolution.get("evidence", []),
            "agent_rounds": raw_resolution.get("agent_rounds", 0),
        })
        trace.end_step()

        tools_used = raw_resolution.get("tools_consulted", [])
        logger.info("[resolver] exception=%s action=%s confidence=%.3f rounds=%d tools=%s tokens_in=%d tokens_out=%d",
                     exception["id"], raw_resolution.get("action"), raw_resolution.get("confidence_score", 0),
                     raw_resolution.get("agent_rounds", 0), tools_used,
                     raw_resolution.get("total_tokens", {}).get("input", 0),
                     raw_resolution.get("total_tokens", {}).get("output", 0))
        for tc in raw_resolution.get("tool_call_records", []):
            logger.info("[resolver:tool] %s latency=%dms", tc["tool"], tc.get("latency_ms", 0))
            await self._send({"type": "tool_called", "trace_id": trace.trace_id, "tool": tc["tool"],
                              "input": tc["input"], "latency_ms": tc.get("latency_ms", 0)})
        await self._send({"type": "pipeline_step", "status": "completed", "trace_id": trace.trace_id, "step": 2,
                          "result": {"action": raw_resolution.get("action"),
                                     "confidence": raw_resolution.get("confidence_score")}})

        # Step 3: Confidence review
        await self._send({"type": "pipeline_step", "status": "active", "trace_id": trace.trace_id, "step": 3, "agent": "confidence"})
        trace.start_step(3, "confidence", self.confidence_agent.model)

        try:
            confidence_review = await self.confidence_agent.run(exception, raw_resolution)
        except Exception as e:
            logger.error("Confidence agent failed: %s", e)
            confidence_review = self.confidence_agent._passthrough(raw_resolution)
            trace.record_error(str(e), is_fallback=True, fallback_reason="Using original confidence score")

        adjusted_confidence = confidence_review.get("adjusted_confidence",
                                                     raw_resolution.get("confidence_score", 0.0))
        raw_resolution["confidence_score"] = adjusted_confidence

        logger.info("[confidence] exception=%s original=%.3f adjusted=%.3f fallback=%s tokens_in=%d tokens_out=%d",
                     exception["id"], raw_resolution.get("confidence_score", 0), adjusted_confidence,
                     confidence_review.get("is_fallback", False),
                     confidence_review.get("tokens", {}).get("input", 0),
                     confidence_review.get("tokens", {}).get("output", 0))

        if adjusted_confidence < settings.escalation_threshold:
            raw_resolution["action"] = "escalate"
            raw_resolution["requires_human_review"] = True

        trace.record_tokens(confidence_review.get("tokens", {}).get("input", 0),
                            confidence_review.get("tokens", {}).get("output", 0),
                            confidence_review.get("cache_creation_tokens", 0),
                            confidence_review.get("cache_read_tokens", 0))
        trace.record_request_id(confidence_review.get("request_id", ""))
        trace.record_result(confidence_review)
        if confidence_review.get("is_fallback"):
            trace.record_error("Confidence review unavailable", is_fallback=True,
                               fallback_reason="Using original confidence score")
        trace.end_step()
        await self._send({"type": "pipeline_step", "status": "completed", "trace_id": trace.trace_id, "step": 3,
                          "result": {"adjusted_confidence": adjusted_confidence,
                                     "factors": confidence_review.get("factors", {})}})

        # Step 4: HITL Gate
        await self._send({"type": "pipeline_step", "status": "active", "trace_id": trace.trace_id, "step": 4, "agent": "hitl_gate"})
        trace.start_step(4, "hitl_gate")

        routing = self.hitl.route(exception, raw_resolution)
        human_decision = None

        logger.info("[hitl_gate] exception=%s routing=%s confidence=%.3f threshold=%.2f",
                     exception["id"], routing, adjusted_confidence, settings.hitl_auto_approve_threshold)

        trace.record_result({"routing": routing, "threshold": settings.hitl_auto_approve_threshold,
                             "confidence": adjusted_confidence})

        if routing == "auto_approved":
            raw_resolution["status"] = "auto_approved"
            raw_resolution["approved_by"] = "system"
            trace.end_step()
            await self._send({"type": "pipeline_step", "status": "completed", "trace_id": trace.trace_id, "step": 4,
                              "result": {"routing": "auto_approved"}})
        else:
            trace.end_step()

            if self.send_fn:
                await self._send({"type": "pipeline_step", "status": "active", "trace_id": trace.trace_id, "step": 5, "agent": "human_review"})
                trace.start_step(5, "human_review")

                human_decision = await self.hitl.request_review(
                    trace.trace_id, exception, raw_resolution, confidence_review, self.send_fn
                )

                if human_decision["decision"] == "approved":
                    raw_resolution["status"] = "human_approved"
                    raw_resolution["approved_by"] = human_decision.get("reviewer_name", "reviewer")
                elif human_decision["decision"] == "overridden":
                    raw_resolution["status"] = "human_overridden"
                    raw_resolution["action"] = human_decision["action"]
                    raw_resolution["approved_by"] = human_decision.get("reviewer_name", "reviewer")
                else:
                    raw_resolution["status"] = "manual_review"
                    raw_resolution["action"] = "escalate"
                    raw_resolution["approved_by"] = ""

                trace.record_result(human_decision)
                trace.end_step()

                db = await get_db()
                await db.execute(
                    """INSERT INTO hitl_decisions (trace_id, exception_id, ai_suggested_action,
                       ai_confidence, confidence_breakdown, human_decision, human_action,
                       human_notes, reviewer_name, response_time_ms)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (trace.trace_id, exception["id"], raw_resolution.get("action"),
                     adjusted_confidence, json.dumps(confidence_review.get("factors", {}), default=str),
                     human_decision["decision"], human_decision.get("action"),
                     human_decision.get("notes", ""), human_decision.get("reviewer_name", "reviewer"),
                     human_decision.get("response_time_ms", 0)),
                )
                await db.commit()

                await self._send({"type": "hitl_acknowledged", "trace_id": trace.trace_id, "pipeline_resumed": True})
                await self._send({"type": "pipeline_step", "status": "completed", "trace_id": trace.trace_id, "step": 5,
                                  "result": human_decision})
            else:
                raw_resolution["status"] = "pending_review"
                raw_resolution["approved_by"] = ""

        # Step 6: Audit
        step_num = 6
        await self._send({"type": "pipeline_step", "status": "active", "trace_id": trace.trace_id, "step": step_num, "agent": "auditor"})
        trace.start_step(step_num, "auditor", self.auditor.model)

        try:
            audit_data = await self.auditor.run(exception, raw_resolution, human_decision)
        except Exception as e:
            logger.error("Auditor failed: %s", e)
            audit_data = self.auditor._fallback_audit(exception, raw_resolution,
                                                       "human" if human_decision else "system")
            trace.record_error(str(e), is_fallback=True, fallback_reason="Template-based audit entry")

        logger.info("[auditor] exception=%s risk=%s decision=%s fallback=%s tokens_in=%d tokens_out=%d",
                     exception["id"], audit_data.get("risk_level"), audit_data.get("decision"),
                     audit_data.get("is_fallback", False),
                     audit_data.get("tokens", {}).get("input", 0),
                     audit_data.get("tokens", {}).get("output", 0))

        trace.record_tokens(audit_data.get("tokens", {}).get("input", 0),
                            audit_data.get("tokens", {}).get("output", 0),
                            audit_data.get("cache_creation_tokens", 0),
                            audit_data.get("cache_read_tokens", 0))
        trace.record_request_id(audit_data.get("request_id", ""))
        trace.record_result(audit_data)
        if audit_data.get("is_fallback"):
            trace.record_error("Auditor API unavailable", is_fallback=True,
                               fallback_reason="Template-based audit entry")
        trace.end_step()
        await self._send({"type": "pipeline_step", "status": "completed", "trace_id": trace.trace_id, "step": step_num,
                          "result": {"risk_level": audit_data.get("risk_level"),
                                     "summary": audit_data.get("summary", "")[:100]}})

        # Finalize
        trace.finalize(
            final_status=raw_resolution.get("status", "pending_review"),
            final_action=raw_resolution.get("action", "escalate"),
            final_confidence=adjusted_confidence,
        )
        await trace.save()

        audit_entry = {
            "trace_id": trace.trace_id,
            "exception_id": exception["id"],
            "audit_id": audit_data.get("audit_id", f"AUD-{exception['id']}"),
            "summary": audit_data.get("summary", ""),
            "decision": audit_data.get("decision", raw_resolution.get("action")),
            "risk_level": audit_data.get("risk_level", "medium"),
            "reviewer": audit_data.get("reviewer", "system"),
            "ai_suggestion": raw_resolution,
            "human_decision": human_decision,
            "compliance_notes": audit_data.get("compliance_notes", ""),
            "model_version": self.resolver.model,
            "prompt_version": self.prompt_version,
            "tokens_used": {"input": trace.trace.total_input_tokens, "output": trace.trace.total_output_tokens},
            "cost_usd": trace.trace.total_cost_usd,
        }
        await log_resolution(audit_entry)

        result = {
            "trace_id": trace.trace_id,
            "resolution": {
                "exception_id": exception["id"],
                "action": raw_resolution.get("action", "escalate"),
                "reasoning": raw_resolution.get("reasoning", ""),
                "confidence_score": adjusted_confidence,
                "evidence": raw_resolution.get("evidence", []),
                "suggested_adjustment": raw_resolution.get("suggested_adjustment"),
                "status": raw_resolution.get("status", "pending_review"),
                "approved_by": raw_resolution.get("approved_by", ""),
                "tools_consulted": raw_resolution.get("tools_consulted", []),
                "agent_rounds": raw_resolution.get("agent_rounds", 0),
            },
            "confidence_breakdown": confidence_review.get("factors", {}),
            "classification": classification,
            "audit": audit_entry,
            "trace": trace.to_dict(),
            "total_tokens": {"input": trace.trace.total_input_tokens, "output": trace.trace.total_output_tokens},
            "total_cost_usd": trace.trace.total_cost_usd,
        }

        logger.info("[pipeline_complete] trace=%s exception=%s action=%s confidence=%.3f status=%s "
                     "tokens_in=%d tokens_out=%d cost=$%.4f",
                     trace.trace_id, exception["id"],
                     raw_resolution.get("action"), adjusted_confidence,
                     raw_resolution.get("status", "unknown"),
                     trace.trace.total_input_tokens, trace.trace.total_output_tokens,
                     trace.trace.total_cost_usd)

        await self._send({"type": "pipeline_completed", "trace_id": trace.trace_id, "result": result})
        return result
