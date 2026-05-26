import json
import logging

import anthropic

from agents.base_agent import BaseAgent
from config.settings import settings

logger = logging.getLogger(__name__)


class ConfidenceAgent(BaseAgent):
    def __init__(self, client: anthropic.AsyncAnthropic, prompt_version: str = "") -> None:
        super().__init__(
            client=client,
            model=settings.resolver_model,
            prompt_file="confidence_system.md",
            max_rounds=1,
            prompt_version=prompt_version,
        )
        self._review_template = self._load_template("confidence_review.md")

    def _build_prompt(self, exception: dict, resolution: dict) -> str:
        return self._review_template.format(
            exception_id=exception.get("id", "N/A"),
            invoice_id=exception.get("invoice_id", "N/A"),
            invoice_amount=f"{exception.get('invoice_amount', 0):,.2f}",
            payment_amount=f"{exception.get('payment_amount', 0):,.2f}",
            currency=exception.get("currency", "INR"),
            transaction_ref=exception.get("transaction_ref", "N/A"),
            vendor_name=exception.get("vendor_name", "N/A"),
            vendor_id=exception.get("vendor_id", "N/A"),
            payment_terms=exception.get("payment_terms", "N/A"),
            resolution_action=resolution.get("action", "N/A"),
            original_confidence=resolution.get("confidence_score", 0),
            reasoning=resolution.get("reasoning", "N/A"),
            evidence=json.dumps(resolution.get("evidence", [])),
            tools_consulted=json.dumps(resolution.get("tools_consulted", [])),
        )

    async def run(self, exception: dict, resolution: dict) -> dict:
        user_content = self._build_prompt(exception, resolution)

        try:
            response = await self.client.messages.create(
                model=self.model,
                max_tokens=1024,
                temperature=0,
                system=[{"type": "text", "text": self.system_prompt, "cache_control": {"type": "ephemeral"}}],
                messages=[{"role": "user", "content": user_content}],
            )
        except (anthropic.RateLimitError, anthropic.APIConnectionError):
            logger.warning("API error during confidence review — returning passthrough")
            return self._passthrough(resolution)
        except anthropic.APIStatusError as e:
            if e.status_code in (500, 529):
                return self._passthrough(resolution)
            raise

        result = self.extract_json(response.content[0].text)

        if "factors" not in result:
            result = self._wrap_legacy(result, resolution)

        usage = response.usage
        result["tokens"] = {"input": usage.input_tokens, "output": usage.output_tokens}
        result["cache_creation_tokens"] = getattr(usage, "cache_creation_input_tokens", 0) or 0
        result["cache_read_tokens"] = getattr(usage, "cache_read_input_tokens", 0) or 0
        result["request_id"] = response._request_id
        result["is_fallback"] = False
        return result

    @staticmethod
    def _passthrough(resolution: dict) -> dict:
        score = resolution.get("confidence_score", 0.0)
        return {
            "factors": {
                "evidence_quality": {"score": score, "reason": "Confidence review unavailable"},
                "pattern_match": {"score": score, "reason": "Confidence review unavailable"},
                "rule_compliance": {"score": score, "reason": "Confidence review unavailable"},
                "historical_precedent": {"score": score, "reason": "Confidence review unavailable"},
                "data_completeness": {"score": score, "reason": "Confidence review unavailable"},
            },
            "adjusted_confidence": score,
            "flags": ["confidence_review_skipped"],
            "adjustment_reason": "Confidence review unavailable — using original score",
            "tokens": {"input": 0, "output": 0},
            "cache_creation_tokens": 0,
            "cache_read_tokens": 0,
            "request_id": "",
            "is_fallback": True,
        }

    @staticmethod
    def _wrap_legacy(result: dict, resolution: dict) -> dict:
        score = result.get("adjusted_confidence", resolution.get("confidence_score", 0.0))
        return {
            "factors": {
                "evidence_quality": {"score": score, "reason": result.get("adjustment_reason", "")},
                "pattern_match": {"score": score, "reason": ""},
                "rule_compliance": {"score": score, "reason": ""},
                "historical_precedent": {"score": score, "reason": ""},
                "data_completeness": {"score": score, "reason": ""},
            },
            "adjusted_confidence": score,
            "flags": result.get("flags", []),
            "adjustment_reason": result.get("adjustment_reason", ""),
        }
