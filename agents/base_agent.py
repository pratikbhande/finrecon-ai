import json
import logging
import re
from abc import ABC, abstractmethod
from typing import Any

import anthropic

from config.settings import settings

logger = logging.getLogger(__name__)

SENSITIVE_FIELDS = {"account_number", "routing_number", "ssn", "pan_number", "aadhaar", "bank_account"}


class BaseAgent(ABC):
    def __init__(
        self,
        client: anthropic.AsyncAnthropic,
        model: str,
        prompt_file: str,
        max_rounds: int | None = None,
        prompt_version: str = "",
    ) -> None:
        self.client = client
        self.model = model
        self.max_rounds = max_rounds or settings.max_agent_rounds
        self.prompt_version = prompt_version
        self.system_prompt = self._load_prompt(prompt_file, prompt_version)
        self.tools: list[dict] = []
        self.tool_handlers: dict[str, Any] = {}

    @staticmethod
    def _load_prompt(filename: str, version: str = "") -> str:
        if version:
            versioned_path = settings.prompts_dir / "system" / version / filename
            if versioned_path.exists():
                return versioned_path.read_text(encoding="utf-8")
        root_path = settings.prompts_dir / "system" / filename
        if root_path.exists():
            return root_path.read_text(encoding="utf-8")
        raise FileNotFoundError(f"Prompt not found: {root_path}")

    @staticmethod
    def _load_template(filename: str) -> str:
        path = settings.prompts_dir / "templates" / filename
        return path.read_text(encoding="utf-8")

    @staticmethod
    def sanitize_for_llm(data: dict) -> tuple[dict, list[str]]:
        redacted_fields = []
        sanitized = {}
        for k, v in data.items():
            if k in SENSITIVE_FIELDS:
                redacted_fields.append(k)
            else:
                sanitized[k] = v
        return sanitized, redacted_fields

    def extract_json(self, text: str) -> dict:
        text = text.strip()
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            pass

        fenced = re.search(r"```(?:json)?\s*\n?(.*?)\n?\s*```", text, re.DOTALL)
        if fenced:
            try:
                return json.loads(fenced.group(1).strip())
            except json.JSONDecodeError:
                pass

        first_brace = text.find("{")
        last_brace = text.rfind("}")
        if first_brace != -1 and last_brace != -1 and last_brace > first_brace:
            try:
                return json.loads(text[first_brace : last_brace + 1])
            except json.JSONDecodeError:
                pass

        logger.warning("Failed to extract JSON from agent response")
        return {}

    @abstractmethod
    async def run(self, *args: Any, **kwargs: Any) -> dict:
        ...
