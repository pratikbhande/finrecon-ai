from enum import Enum

from pydantic import BaseModel, Field, field_validator


class ResolutionAction(str, Enum):
    APPROVE_MATCH = "approve_match"
    ADJUST_AMOUNT = "adjust_amount"
    ESCALATE = "escalate"
    REJECT = "reject"


class ResolutionStatus(str, Enum):
    AUTO_APPROVED = "auto_approved"
    PENDING_REVIEW = "pending_review"
    MANUAL_REVIEW = "manual_review"
    HUMAN_APPROVED = "human_approved"
    HUMAN_OVERRIDDEN = "human_overridden"


class Resolution(BaseModel):
    exception_id: str
    action: ResolutionAction
    reasoning: str
    confidence_score: float = Field(ge=0.0, le=1.0)
    evidence: list[str] = Field(default_factory=list)
    suggested_adjustment: float | None = None
    requires_human_review: bool = False
    status: ResolutionStatus = ResolutionStatus.PENDING_REVIEW
    tools_consulted: list[str] = Field(default_factory=list)
    total_tokens: dict = Field(default_factory=dict)
    agent_rounds: int = 0
    model: str = ""
    prompt_version: str = ""
    request_id: str = ""
    approved_by: str = ""
    cost_usd: float = 0.0

    @field_validator("confidence_score")
    @classmethod
    def enforce_escalation_on_low_confidence(cls, v: float, info) -> float:
        if v < 0.5 and info.data.get("action") != ResolutionAction.ESCALATE:
            raise ValueError("Confidence below 0.5 requires escalation")
        return v


class ConfidenceReview(BaseModel):
    original_confidence: float = Field(ge=0.0, le=1.0)
    adjusted_confidence: float = Field(ge=0.0, le=1.0)
    adjustment_reason: str
    flags: list[str] = Field(default_factory=list)
