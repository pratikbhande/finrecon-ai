import json
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from agents.base_agent import BaseAgent


class ConcreteAgent(BaseAgent):
    async def run(self, *args, **kwargs):
        return {}


@pytest.fixture
def agent():
    client = AsyncMock()
    with patch.object(BaseAgent, "_load_prompt", return_value="test prompt"):
        return ConcreteAgent(
            client=client,
            model="claude-sonnet-4-20250514",
            prompt_file="resolver_system.md",
        )


class TestExtractJson:
    def test_pure_json(self, agent):
        text = '{"action": "approve_match", "confidence_score": 0.9}'
        result = agent.extract_json(text)
        assert result["action"] == "approve_match"
        assert result["confidence_score"] == 0.9

    def test_markdown_fenced_json(self, agent):
        text = '```json\n{"action": "escalate", "confidence_score": 0.3}\n```'
        result = agent.extract_json(text)
        assert result["action"] == "escalate"

    def test_text_with_embedded_json(self, agent):
        text = 'Here is my analysis:\n{"action": "reject", "confidence_score": 0.85}\nEnd.'
        result = agent.extract_json(text)
        assert result["action"] == "reject"

    def test_invalid_json_returns_empty(self, agent):
        result = agent.extract_json("This is not JSON at all")
        assert result == {}

    def test_empty_string(self, agent):
        result = agent.extract_json("")
        assert result == {}


class TestValidateResolution:
    def test_valid_resolution(self, agent, sample_resolution):
        result = agent.validate_resolution(sample_resolution, "EXC-TEST-001")
        assert result["action"] == "approve_match"
        assert result["confidence_score"] == 0.93

    def test_missing_fields_escalates(self, agent):
        incomplete = {"exception_id": "EXC-001"}
        result = agent.validate_resolution(incomplete, "EXC-001")
        assert result["action"] == "escalate"
        assert result["requires_human_review"] is True
        assert result["confidence_score"] == 0.0

    def test_low_confidence_forces_escalation(self, agent):
        resolution = {
            "exception_id": "EXC-001",
            "action": "approve_match",
            "reasoning": "Looks fine",
            "confidence_score": 0.3,
        }
        result = agent.validate_resolution(resolution, "EXC-001")
        assert result["action"] == "escalate"
        assert result["requires_human_review"] is True

    def test_confidence_clamped_to_range(self, agent):
        resolution = {
            "exception_id": "EXC-001",
            "action": "approve_match",
            "reasoning": "Test",
            "confidence_score": 1.5,
        }
        result = agent.validate_resolution(resolution, "EXC-001")
        assert result["confidence_score"] == 1.0

    def test_string_confidence_converted(self, agent):
        resolution = {
            "exception_id": "EXC-001",
            "action": "approve_match",
            "reasoning": "Test",
            "confidence_score": "0.85",
        }
        result = agent.validate_resolution(resolution, "EXC-001")
        assert result["confidence_score"] == 0.85
