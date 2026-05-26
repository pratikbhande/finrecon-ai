import asyncio
import json
import time
from pathlib import Path

import anthropic
from rich.console import Console
from rich.table import Table
from rich import box

from agents.resolver_agent import ResolverAgent
from agents.orchestrator_agent import OrchestratorAgent
from config.settings import settings
from evaluation.metrics import EvaluationMetrics

console = Console()

PROMPT_VERSIONS = {
    "default": "",
    "v1": "v1",
    "v2_concise": "v2",
}


class Evaluator:
    def __init__(
        self,
        client: anthropic.AsyncAnthropic,
        runs_per_version: int = 2,
    ) -> None:
        self.client = client
        self.runs_per_version = runs_per_version
        self.metrics = EvaluationMetrics()

    def _load_test_exceptions(self) -> list[dict]:
        path = Path(__file__).parent / "benchmarks" / "test_exceptions.json"
        with open(path) as f:
            return json.load(f)

    async def _evaluate_single(
        self,
        exception: dict,
        prompt_version: str,
    ) -> dict:
        version_str = PROMPT_VERSIONS.get(prompt_version, prompt_version)
        orchestrator = OrchestratorAgent(self.client, version_str)
        classification = await orchestrator.run(exception)
        exception["type"] = classification["category"]

        classifier_cost = settings.calculate_cost(
            settings.classifier_model,
            classification["tokens"]["input"],
            classification["tokens"]["output"],
            classification.get("cache_creation_tokens", 0),
            classification.get("cache_read_tokens", 0),
        )

        resolver = ResolverAgent(self.client, version_str)

        start = time.time()
        result = await resolver.run(exception)
        latency = time.time() - start

        total_tokens = result.get("total_tokens", {})
        resolver_cost = settings.calculate_cost(
            settings.resolver_model,
            total_tokens.get("input", 0),
            total_tokens.get("output", 0),
            result.get("cache_creation_tokens", 0),
            result.get("cache_read_tokens", 0),
        )

        return {
            "exception_id": exception["id"],
            "prompt_version": prompt_version,
            "action": result.get("action", "escalate"),
            "confidence_score": result.get("confidence_score", 0.0),
            "reasoning": result.get("reasoning", ""),
            "tools_consulted": result.get("tools_consulted", []),
            "agent_rounds": result.get("agent_rounds", 0),
            "tokens": {
                "classifier": classification["tokens"],
                "resolver": total_tokens,
            },
            "cost_usd": classifier_cost + resolver_cost,
            "cost_breakdown": {
                "classifier": round(classifier_cost, 6),
                "resolver": round(resolver_cost, 6),
            },
            "latency": latency,
        }

    async def run_single_version(self, prompt_version: str = "default") -> dict:
        test_exceptions = self._load_test_exceptions()
        test_subset = test_exceptions[:5]
        results = []

        for exc in test_subset:
            result = await self._evaluate_single(exc, prompt_version)
            results.append(result)

        accuracy = self.metrics.accuracy(results, test_exceptions)
        avg_confidence = sum(r.get("confidence_score", 0) for r in results) / len(results) if results else 0
        total_cost = sum(r.get("cost_usd", 0) for r in results)

        return {
            "prompt_version": prompt_version,
            "total_exceptions": len(results),
            "accuracy": accuracy,
            "avg_confidence": round(avg_confidence, 3),
            "total_cost": round(total_cost, 4),
            "results": results,
        }

    async def run(self) -> dict:
        test_exceptions = self._load_test_exceptions()

        # Limit to first 5 for demo speed
        test_subset = test_exceptions[:5]

        report: dict = {"versions": {}, "ground_truth": test_exceptions}

        for version in PROMPT_VERSIONS:
            version_results: list[dict] = []
            multi_run: dict[str, list[dict]] = {}

            for exc in test_subset:
                exc_runs = []
                for run_idx in range(self.runs_per_version):
                    result = await self._evaluate_single(exc, version)
                    version_results.append(result)
                    exc_runs.append(result)
                multi_run[exc["id"]] = exc_runs

            report["versions"][version] = {
                "results": version_results,
                "multi_run": multi_run,
                "accuracy": self.metrics.accuracy(version_results, test_exceptions),
                "false_approve_rate": self.metrics.false_approve_rate(version_results, test_exceptions),
                "consistency": self.metrics.consistency_score(multi_run),
                "calibration": self.metrics.calibration_score(version_results, test_exceptions),
                "avg_cost": self.metrics.avg_cost(version_results),
                "avg_latency": self.metrics.avg_latency(version_results),
                "action_distribution": self.metrics.action_distribution(version_results),
            }

        return report

    def print_report(self, report: dict) -> None:
        comparison = Table(
            title="Prompt Version Comparison",
            box=box.DOUBLE_EDGE,
            border_style="cyan",
        )
        comparison.add_column("Metric", style="bold", width=25)
        for version in report["versions"]:
            comparison.add_column(version, justify="right", width=20)

        metric_rows = [
            ("Accuracy", "accuracy", ".1%"),
            ("False Approve Rate", "false_approve_rate", ".1%"),
            ("Consistency", "consistency", ".1%"),
            ("Calibration", "calibration", ".2f"),
            ("Avg Cost (USD)", "avg_cost", ".4f"),
            ("Avg Latency (s)", "avg_latency", ".1f"),
        ]

        for label, key, fmt in metric_rows:
            values = []
            for version in report["versions"]:
                v = report["versions"][version][key]
                if fmt == ".1%":
                    values.append(f"{v:.1%}")
                elif fmt == ".4f":
                    values.append(f"${v:.4f}")
                elif fmt == ".1f":
                    values.append(f"{v:.1f}s")
                else:
                    values.append(f"{v:{fmt}}")
            comparison.add_row(label, *values)

        console.print(comparison)
        console.print()

        for version, data in report["versions"].items():
            dist = data["action_distribution"]
            console.print(f"  [bold]{version}[/bold] action distribution: {dict(dist)}")

        console.print()
