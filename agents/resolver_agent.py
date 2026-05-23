import json
import logging
import time

import anthropic

from agents.base_agent import BaseAgent
from config.settings import settings
from tools.registry import ToolRegistry

logger = logging.getLogger(__name__)


class ResolverAgent(BaseAgent):
    def __init__(
        self,
        client: anthropic.AsyncAnthropic,
        prompt_version: str = "v1",
        max_rounds: int | None = None,
    ) -> None:
        super().__init__(
            client=client,
            model=settings.resolver_model,
            prompt_file="resolver_system.md",
            max_rounds=max_rounds,
            prompt_version=prompt_version,
        )
        registry = ToolRegistry()
        self.tools = registry.get_all_tools()
        self.tool_handlers = registry.handlers
        self._analysis_template = self._load_template("exception_analysis.md")

    def _build_prompt(self, exception: dict) -> str:
        metadata_str = json.dumps(exception.get("metadata", {}), indent=2)
        return self._analysis_template.format(
            exception_id=exception["id"],
            invoice_id=exception["invoice_id"],
            invoice_amount=f"{exception['invoice_amount']:,.2f}",
            payment_amount=f"{exception['payment_amount']:,.2f}",
            currency=exception.get("currency", "INR"),
            vendor_name=exception["vendor_name"],
            vendor_id=exception["vendor_id"],
            invoice_date=exception.get("invoice_date", "N/A"),
            payment_date=exception.get("payment_date", "N/A"),
            payment_terms=exception.get("payment_terms", "N/A"),
            transaction_ref=exception["transaction_ref"],
            metadata=metadata_str,
            exception_type=exception.get("type", "unknown"),
        )

    async def run(self, exception: dict) -> dict:
        messages: list[dict] = [{"role": "user", "content": self._build_prompt(exception)}]
        rounds = 0
        total_tokens = {"input": 0, "output": 0}
        cache_creation_total = 0
        cache_read_total = 0
        tools_called: list[str] = []
        tool_call_records: list[dict] = []
        thinking_text_parts: list[str] = []
        last_request_id = ""
        all_pii_redacted: list[str] = []

        while rounds < self.max_rounds:
            rounds += 1

            try:
                response = await self.client.messages.create(
                    model=self.model,
                    max_tokens=16000,
                    temperature=0,
                    thinking={"type": "enabled", "budget_tokens": settings.thinking_budget_tokens},
                    system=[{"type": "text", "text": self.system_prompt, "cache_control": {"type": "ephemeral"}}],
                    tools=self.tools,
                    messages=messages,
                )
            except (anthropic.RateLimitError, anthropic.APIConnectionError, anthropic.APIStatusError) as e:
                if isinstance(e, anthropic.APIStatusError) and e.status_code not in (500, 529):
                    raise
                logger.error("API error in resolver round %d: %s", rounds, e)
                raise

            usage = response.usage
            total_tokens["input"] += usage.input_tokens
            total_tokens["output"] += usage.output_tokens
            cache_creation_total += getattr(usage, "cache_creation_input_tokens", 0) or 0
            cache_read_total += getattr(usage, "cache_read_input_tokens", 0) or 0
            last_request_id = response._request_id

            for block in response.content:
                if block.type == "thinking":
                    thinking_text_parts.append(block.thinking)

            if response.stop_reason == "end_turn":
                text_blocks = [b for b in response.content if b.type == "text"]
                if text_blocks:
                    result = self.extract_json(text_blocks[0].text)
                    result["tools_consulted"] = tools_called
                    result["tool_call_records"] = tool_call_records
                    result["total_tokens"] = total_tokens
                    result["cache_creation_tokens"] = cache_creation_total
                    result["cache_read_tokens"] = cache_read_total
                    result["agent_rounds"] = rounds
                    result["request_id"] = last_request_id
                    result["thinking_text"] = "\n\n".join(thinking_text_parts)
                    result["pii_fields_redacted"] = all_pii_redacted
                    return result

            if response.stop_reason == "max_tokens":
                logger.warning("Response truncated at max_tokens in round %d", rounds)
                break

            if response.stop_reason == "tool_use":
                tool_use_blocks = [b for b in response.content if b.type == "tool_use"]
                messages.append({"role": "assistant", "content": response.content})

                tool_results = []
                for block in tool_use_blocks:
                    if block.name == "submit_resolution":
                        result = dict(block.input)
                        result["tools_consulted"] = tools_called
                        result["tool_call_records"] = tool_call_records
                        result["total_tokens"] = total_tokens
                        result["cache_creation_tokens"] = cache_creation_total
                        result["cache_read_tokens"] = cache_read_total
                        result["agent_rounds"] = rounds
                        result["request_id"] = last_request_id
                        result["thinking_text"] = "\n\n".join(thinking_text_parts)
                        result["pii_fields_redacted"] = all_pii_redacted
                        return result

                    tools_called.append(block.name)
                    tool_start = time.time()

                    try:
                        handler = self.tool_handlers[block.name]
                        raw_result = await handler(**block.input)

                        if isinstance(raw_result, dict):
                            sanitized, redacted = self.sanitize_for_llm(raw_result)
                            all_pii_redacted.extend(redacted)
                        else:
                            sanitized = raw_result
                            redacted = []

                        tool_latency = int((time.time() - tool_start) * 1000)
                        tool_call_records.append({
                            "tool": block.name,
                            "input": block.input,
                            "output": sanitized if isinstance(sanitized, dict) else raw_result,
                            "latency_ms": tool_latency,
                        })

                        tool_results.append({
                            "type": "tool_result",
                            "tool_use_id": block.id,
                            "content": json.dumps(sanitized if isinstance(sanitized, dict) else raw_result, default=str),
                        })
                    except Exception as e:
                        logger.error("Tool %s failed: %s", block.name, e)
                        tool_latency = int((time.time() - tool_start) * 1000)
                        tool_call_records.append({
                            "tool": block.name,
                            "input": block.input,
                            "output": {"error": str(e)},
                            "latency_ms": tool_latency,
                        })
                        tool_results.append({
                            "type": "tool_result",
                            "tool_use_id": block.id,
                            "is_error": True,
                            "content": f"Error: {e}",
                        })

                messages.append({"role": "user", "content": tool_results})

        return {
            "exception_id": exception["id"],
            "action": "escalate",
            "reasoning": "Agent reached maximum reasoning rounds without resolution",
            "confidence_score": 0.0,
            "evidence": [],
            "suggested_adjustment": None,
            "requires_human_review": True,
            "tools_consulted": tools_called,
            "tool_call_records": tool_call_records,
            "total_tokens": total_tokens,
            "cache_creation_tokens": cache_creation_total,
            "cache_read_tokens": cache_read_total,
            "agent_rounds": rounds,
            "request_id": last_request_id,
            "thinking_text": "\n\n".join(thinking_text_parts),
            "pii_fields_redacted": all_pii_redacted,
        }
