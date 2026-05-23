import json
import logging
from datetime import datetime, timezone

import anthropic

from agents.base_agent import BaseAgent

logger = logging.getLogger(__name__)


class AuditorAgent(BaseAgent):
    def __init__(self, client: anthropic.AsyncAnthropic, prompt_version: str = "v1") -> None:
        super().__init__(
            client=client,
            model="claude-sonnet-4-20250514",
            prompt_file="auditor_system.md",
            max_rounds=1,
            prompt_version=prompt_version,
        )

    async def run(self, exception: dict, resolution: dict, human_decision: dict | None = None) -> dict:
        reviewer = "human" if human_decision else "system"
        final_action = (human_decision or {}).get("action", resolution.get("action", "escalate"))

        user_content = (
            f"## Exception Summary\n"
            f"Exception ID: {exception.get('id')}\n"
            f"Invoice: {exception.get('invoice_id')} — {exception.get('currency', 'INR')} {exception.get('invoice_amount', 0):,.2f}\n"
            f"Payment: {exception.get('transaction_ref')} — {exception.get('currency', 'INR')} {exception.get('payment_amount', 0):,.2f}\n"
            f"Vendor: {exception.get('vendor_name')} ({exception.get('vendor_id')})\n"
            f"Type: {exception.get('type', 'unknown')}\n\n"
            f"## AI Resolution\n"
            f"Action: {resolution.get('action')}\n"
            f"Confidence: {resolution.get('confidence_score')}\n"
            f"Reasoning: {resolution.get('reasoning')}\n"
            f"Evidence: {json.dumps(resolution.get('evidence', []))}\n"
            f"Tools: {json.dumps(resolution.get('tools_consulted', []))}\n\n"
            f"## Final Decision\n"
            f"Reviewer: {reviewer}\n"
            f"Final Action: {final_action}\n"
        )

        if human_decision:
            user_content += f"Human Notes: {human_decision.get('notes', 'N/A')}\n"

        try:
            response = await self.client.messages.create(
                model=self.model,
                max_tokens=512,
                temperature=0,
                system=[{"type": "text", "text": self.system_prompt, "cache_control": {"type": "ephemeral"}}],
                messages=[{"role": "user", "content": user_content}],
            )
        except (anthropic.RateLimitError, anthropic.APIConnectionError):
            logger.warning("API error during audit — generating fallback")
            return self._fallback_audit(exception, resolution, reviewer)
        except anthropic.APIStatusError as e:
            if e.status_code in (500, 529):
                return self._fallback_audit(exception, resolution, reviewer)
            raise

        result = self.extract_json(response.content[0].text)
        result["exception_id"] = exception["id"]
        usage = response.usage
        result["tokens"] = {"input": usage.input_tokens, "output": usage.output_tokens}
        result["cache_creation_tokens"] = getattr(usage, "cache_creation_input_tokens", 0) or 0
        result["cache_read_tokens"] = getattr(usage, "cache_read_input_tokens", 0) or 0
        result["request_id"] = response._request_id
        result["is_fallback"] = False
        return result

    @staticmethod
    def _fallback_audit(exception: dict, resolution: dict, reviewer: str) -> dict:
        return {
            "audit_id": f"AUD-FALLBACK-{exception['id']}",
            "exception_id": exception["id"],
            "summary": f"Exception {exception['id']}: {resolution.get('action', 'unknown')} with confidence {resolution.get('confidence_score', 0)}. Audit generated from fallback template.",
            "decision": resolution.get("action", "escalated"),
            "risk_level": "high",
            "reviewer": reviewer,
            "compliance_notes": "Audit generated from fallback template — API was unavailable",
            "tokens": {"input": 0, "output": 0},
            "cache_creation_tokens": 0,
            "cache_read_tokens": 0,
            "request_id": "",
            "is_fallback": True,
        }
