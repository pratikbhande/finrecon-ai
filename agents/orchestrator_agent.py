import json
import logging

import anthropic

from agents.base_agent import BaseAgent
from config.settings import settings
from models.exception_model import ExceptionType

logger = logging.getLogger(__name__)

VALID_CATEGORIES = {e.value for e in ExceptionType}


class OrchestratorAgent(BaseAgent):
    def __init__(self, client: anthropic.AsyncAnthropic, prompt_version: str = "") -> None:
        super().__init__(
            client=client,
            model=settings.classifier_model,
            prompt_file="orchestrator_system.md",
            max_rounds=1,
            prompt_version=prompt_version,
        )
        self._classify_template = self._load_template("classify_exception.md")

    def _build_prompt(self, exception: dict) -> str:
        return self._classify_template.format(
            invoice_id=exception.get("invoice_id", "N/A"),
            invoice_amount=f"{exception.get('invoice_amount', 0):,.2f}",
            payment_amount=f"{exception.get('payment_amount', 0):,.2f}",
            currency=exception.get("currency", "INR"),
            transaction_ref=exception.get("transaction_ref", "N/A"),
            vendor_name=exception.get("vendor_name", "N/A"),
            vendor_id=exception.get("vendor_id", "N/A"),
            invoice_date=exception.get("invoice_date", "N/A"),
            payment_date=exception.get("payment_date", "N/A"),
            payment_terms=exception.get("payment_terms", "N/A"),
            metadata=json.dumps(exception.get("metadata", {}), indent=2),
        )

    async def run(self, exception: dict) -> dict:
        user_content = self._build_prompt(exception)

        try:
            response = await self.client.messages.create(
                model=self.model,
                max_tokens=64,
                temperature=0,
                system=[{"type": "text", "text": self.system_prompt, "cache_control": {"type": "ephemeral"}}],
                messages=[{"role": "user", "content": user_content}],
            )
        except (anthropic.RateLimitError, anthropic.APIConnectionError):
            logger.warning("API error during classification — defaulting to amount_mismatch")
            return self._build_result("amount_mismatch", 0, 0, 0, 0, "", is_fallback=True)
        except anthropic.APIStatusError as e:
            if e.status_code in (500, 529):
                return self._build_result("amount_mismatch", 0, 0, 0, 0, "", is_fallback=True)
            raise

        category = response.content[0].text.strip().lower()
        if category not in VALID_CATEGORIES:
            logger.warning("Unknown category '%s' — defaulting to amount_mismatch", category)
            category = "amount_mismatch"

        usage = response.usage
        return self._build_result(
            category,
            usage.input_tokens,
            usage.output_tokens,
            getattr(usage, "cache_creation_input_tokens", 0) or 0,
            getattr(usage, "cache_read_input_tokens", 0) or 0,
            response._request_id,
        )

    @staticmethod
    def _build_result(
        category: str, input_tokens: int, output_tokens: int,
        cache_creation: int, cache_read: int,
        request_id: str, is_fallback: bool = False,
    ) -> dict:
        return {
            "category": category,
            "tokens": {"input": input_tokens, "output": output_tokens},
            "cache_creation_tokens": cache_creation,
            "cache_read_tokens": cache_read,
            "request_id": request_id,
            "is_fallback": is_fallback,
        }
