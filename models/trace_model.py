from datetime import datetime, timezone
from pydantic import BaseModel, Field


class ConfidenceFactor(BaseModel):
    score: float = Field(ge=0.0, le=1.0)
    reason: str


class ConfidenceBreakdown(BaseModel):
    factors: dict[str, ConfidenceFactor] = Field(default_factory=dict)
    weights: dict[str, float] = Field(default_factory=lambda: {
        "evidence_quality": 0.25,
        "pattern_match": 0.20,
        "rule_compliance": 0.25,
        "historical_precedent": 0.15,
        "data_completeness": 0.15,
    })
    adjusted_confidence: float = Field(ge=0.0, le=1.0, default=0.0)
    flags: list[str] = Field(default_factory=list)
    adjustment_reason: str = ""


class ToolCallRecord(BaseModel):
    tool: str
    input: dict
    output: dict | list = Field(default_factory=dict)
    latency_ms: int = 0


class TraceStep(BaseModel):
    step_number: int
    agent_name: str
    model: str | None = None
    started_at: str = ""
    completed_at: str = ""
    latency_ms: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    cache_creation_tokens: int = 0
    cache_read_tokens: int = 0
    request_id: str = ""
    thinking_text: str | None = None
    tool_calls: list[ToolCallRecord] = Field(default_factory=list)
    result: dict = Field(default_factory=dict)
    pii_fields_redacted: list[str] = Field(default_factory=list)
    cost_usd: float = 0.0
    error: str | None = None
    is_fallback: bool = False
    fallback_reason: str | None = None


class Trace(BaseModel):
    trace_id: str
    exception_id: str
    started_at: str
    completed_at: str | None = None
    prompt_version: str
    total_input_tokens: int = 0
    total_output_tokens: int = 0
    total_cost_usd: float = 0.0
    final_status: str | None = None
    final_action: str | None = None
    final_confidence: float | None = None
    exception_data: dict = Field(default_factory=dict)
    steps: list[TraceStep] = Field(default_factory=list)
