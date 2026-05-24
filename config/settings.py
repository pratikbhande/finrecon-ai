from pathlib import Path

from pydantic_settings import BaseSettings
from pydantic import Field


BASE_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    anthropic_api_key: str = Field(default="", description="Anthropic API key")

    classifier_model: str = "claude-haiku-4-5-20251001"
    resolver_model: str = "claude-sonnet-4-20250514"

    max_agent_rounds: int = 10
    temperature: float = 0.0
    max_tokens: int = 1024
    thinking_budget_tokens: int = 10000

    hitl_auto_approve_threshold: float = 0.9
    hitl_auto_approve_max_amount: float = 10_000.0
    escalation_threshold: float = 0.5

    prompt_version: str = "v1"

    concurrency_limit: int = 10
    max_retries: int = 3
    retry_base_delay: float = 1.0

    prompts_dir: Path = BASE_DIR / "prompts"
    data_dir: Path = BASE_DIR / "data"
    storage_dir: Path = BASE_DIR / "storage"
    db_path: Path = BASE_DIR / "storage" / "finrecon.db"

    sonnet_input_cost: float = 3.0
    sonnet_output_cost: float = 15.0
    haiku_input_cost: float = 0.80
    haiku_output_cost: float = 4.0

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8"}

    def calculate_cost(self, model: str, input_tokens: int, output_tokens: int) -> float:
        if "haiku" in model:
            return (input_tokens * self.haiku_input_cost + output_tokens * self.haiku_output_cost) / 1_000_000
        return (input_tokens * self.sonnet_input_cost + output_tokens * self.sonnet_output_cost) / 1_000_000


settings = Settings()
