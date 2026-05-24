from datetime import datetime

from pydantic import BaseModel, Field


class AuditEntry(BaseModel):
    audit_id: str
    exception_id: str
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    summary: str
    decision: str
    risk_level: str
    reviewer: str
    ai_suggestion: dict
    human_decision: dict | None = None
    tools_consulted: list[str]
    model_version: str
    prompt_version: str
    tokens_used: dict
    cost_usd: float
    request_id: str
    compliance_notes: str = ""
