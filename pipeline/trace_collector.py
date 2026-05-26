import json
import time
import uuid
from datetime import datetime, timezone

from db.database import get_db
from models.trace_model import Trace, TraceStep, ToolCallRecord
from config.settings import settings


def generate_trace_id() -> str:
    return f"trc_{uuid.uuid4().hex[:12]}"


class TraceCollector:
    def __init__(self, exception_id: str, exception_data: dict, prompt_version: str) -> None:
        self.trace = Trace(
            trace_id=generate_trace_id(),
            exception_id=exception_id,
            started_at=datetime.now(timezone.utc).isoformat(),
            prompt_version=prompt_version,
            exception_data=exception_data,
        )
        self._current_step_start: float | None = None

    @property
    def trace_id(self) -> str:
        return self.trace.trace_id

    def start_step(self, step_number: int, agent_name: str, model: str | None = None) -> None:
        self._current_step_start = time.time()
        step = TraceStep(
            step_number=step_number,
            agent_name=agent_name,
            model=model,
            started_at=datetime.now(timezone.utc).isoformat(),
        )
        self.trace.steps.append(step)

    def _current_step(self) -> TraceStep:
        return self.trace.steps[-1]

    def record_tokens(self, input_tokens: int, output_tokens: int,
                      cache_creation: int = 0, cache_read: int = 0) -> None:
        step = self._current_step()
        step.input_tokens = input_tokens
        step.output_tokens = output_tokens
        step.cache_creation_tokens = cache_creation
        step.cache_read_tokens = cache_read
        self.trace.total_input_tokens += input_tokens
        self.trace.total_output_tokens += output_tokens

    def record_request_id(self, request_id: str) -> None:
        self._current_step().request_id = request_id

    def record_thinking(self, thinking_text: str) -> None:
        self._current_step().thinking_text = thinking_text

    def record_tool_call(self, tool: str, input_data: dict, output_data: dict, latency_ms: int) -> None:
        self._current_step().tool_calls.append(
            ToolCallRecord(tool=tool, input=input_data, output=output_data, latency_ms=latency_ms)
        )

    def record_pii_redacted(self, fields: list[str]) -> None:
        self._current_step().pii_fields_redacted.extend(fields)

    def record_result(self, result: dict) -> None:
        self._current_step().result = result

    def record_error(self, error: str, is_fallback: bool = False, fallback_reason: str | None = None) -> None:
        step = self._current_step()
        step.error = error
        step.is_fallback = is_fallback
        step.fallback_reason = fallback_reason

    def end_step(self) -> None:
        step = self._current_step()
        step.completed_at = datetime.now(timezone.utc).isoformat()
        if self._current_step_start:
            step.latency_ms = int((time.time() - self._current_step_start) * 1000)
        self._current_step_start = None

    def finalize(self, final_status: str, final_action: str, final_confidence: float) -> None:
        self.trace.completed_at = datetime.now(timezone.utc).isoformat()
        self.trace.final_status = final_status
        self.trace.final_action = final_action
        self.trace.final_confidence = final_confidence
        total_cost = 0.0
        for step in self.trace.steps:
            step_model = step.model or settings.resolver_model
            step_cost = settings.calculate_cost(
                step_model,
                step.input_tokens,
                step.output_tokens,
                step.cache_creation_tokens,
                step.cache_read_tokens,
            )
            step.cost_usd = step_cost
            total_cost += step_cost
        self.trace.total_cost_usd = total_cost

    async def save(self) -> None:
        db = await get_db()

        await db.execute(
            """INSERT INTO traces (trace_id, exception_id, started_at, completed_at, prompt_version,
               total_input_tokens, total_output_tokens, total_cost_usd,
               final_status, final_action, final_confidence, exception_data)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                self.trace.trace_id, self.trace.exception_id,
                self.trace.started_at, self.trace.completed_at, self.trace.prompt_version,
                self.trace.total_input_tokens, self.trace.total_output_tokens,
                self.trace.total_cost_usd, self.trace.final_status,
                self.trace.final_action, self.trace.final_confidence,
                json.dumps(self.trace.exception_data, default=str),
            ),
        )

        for step in self.trace.steps:
            await db.execute(
                """INSERT INTO trace_steps (trace_id, step_number, agent_name, model,
                   started_at, completed_at, latency_ms, input_tokens, output_tokens,
                   cache_creation_tokens, cache_read_tokens, request_id,
                   thinking_text, tool_calls, result, pii_fields_redacted,
                   cost_usd, error, is_fallback, fallback_reason)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    self.trace.trace_id, step.step_number, step.agent_name, step.model,
                    step.started_at, step.completed_at, step.latency_ms,
                    step.input_tokens, step.output_tokens,
                    step.cache_creation_tokens, step.cache_read_tokens,
                    step.request_id, step.thinking_text,
                    json.dumps([tc.model_dump() for tc in step.tool_calls], default=str),
                    json.dumps(step.result, default=str),
                    json.dumps(step.pii_fields_redacted),
                    step.cost_usd,
                    step.error, step.is_fallback, step.fallback_reason,
                ),
            )

        await db.commit()

    def to_dict(self) -> dict:
        return self.trace.model_dump(mode="json")
