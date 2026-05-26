import json
import logging
from datetime import datetime, timezone

import anthropic

from agents.base_agent import BaseAgent
from config.settings import settings

logger = logging.getLogger(__name__)


class AuditorAgent(BaseAgent):
    def __init__(self, client: anthropic.AsyncAnthropic, prompt_version: str = "") -> None:
        super().__init__(
            client=client,
            model=settings.resolver_model,
            prompt_file="auditor_system.md",
            max_rounds=1,
            prompt_version=prompt_version,
        )
        self._audit_template = self._load_template("audit_entry.md")

    def _build_prompt(self, exception: dict, resolution: dict, human_decision: dict | None = None) -> str:
        reviewer = "human" if human_decision else "system"
        final_action = (human_decision or {}).get("action", resolution.get("action", "escalate"))
        human_notes = (human_decision or {}).get("notes", "N/A") if human_decision else "N/A"

        return self._audit_template.format(
            exception_id=exception.get("id", "N/A"),
            exception_type=exception.get("type", "unknown"),
            invoice_id=exception.get("invoice_id", "N/A"),
            invoice_amount=f"{exception.get('invoice_amount', 0):,.2f}",
            payment_amount=f"{exception.get('payment_amount', 0):,.2f}",
            currency=exception.get("currency", "INR"),
            transaction_ref=exception.get("transaction_ref", "N/A"),
            vendor_name=exception.get("vendor_name", "N/A"),
            vendor_id=exception.get("vendor_id", "N/A"),
            resolution_action=resolution.get("action", "N/A"),
            confidence_score=resolution.get("confidence_score", 0),
            reasoning=resolution.get("reasoning", "N/A"),
            evidence=json.dumps(resolution.get("evidence", [])),
            tools_consulted=json.dumps(resolution.get("tools_consulted", [])),
            reviewer=reviewer,
            final_action=final_action,
            human_notes=human_notes,
        )

    async def run(self, exception: dict, resolution: dict, human_decision: dict | None = None) -> dict:
        user_content = self._build_prompt(exception, resolution, human_decision)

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
