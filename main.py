"""
finrecon-ai: Financial Reconciliation Exception Resolution System
Demo entry point — showcases the full pipeline
"""

import asyncio
import json
import sys
from pathlib import Path

from anthropic import AsyncAnthropic
from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.progress import Progress, SpinnerColumn, TextColumn
from rich import box

console = Console()
DATA_DIR = Path(__file__).parent / "data"


def load_sample_exceptions() -> list[dict]:
    path = DATA_DIR / "exceptions" / "sample_exceptions.json"
    with open(path) as f:
        return json.load(f)


def print_header() -> None:
    console.print(
        Panel(
            "[bold cyan]finrecon-ai[/bold cyan]\n"
            "[dim]Financial Reconciliation Exception Resolution System[/dim]\n\n"
            "Multi-agent AI pipeline for automated exception resolution\n"
            "with human-in-the-loop oversight and audit trail generation.",
            title="[bold white]FinRecon AI[/bold white]",
            border_style="cyan",
            padding=(1, 4),
        )
    )
    console.print()


def print_exception_summary(exc: dict, index: int) -> None:
    diff = exc["invoice_amount"] - exc["payment_amount"]
    diff_pct = (abs(diff) / exc["invoice_amount"] * 100) if exc["invoice_amount"] > 0 else 0

    panel = Panel(
        f"[bold]Invoice:[/bold] {exc['invoice_id']} — {exc.get('currency', 'INR')} {exc['invoice_amount']:,.2f}\n"
        f"[bold]Payment:[/bold] {exc['transaction_ref']} — {exc.get('currency', 'INR')} {exc['payment_amount']:,.2f}\n"
        f"[bold]Difference:[/bold] {exc.get('currency', 'INR')} {diff:,.2f} ({diff_pct:.1f}%)\n"
        f"[bold]Vendor:[/bold] {exc['vendor_name']} ({exc['vendor_id']})\n"
        f"[bold]Dates:[/bold] Invoice {exc['invoice_date']} → Payment {exc['payment_date'] or 'N/A'}",
        title=f"[bold]Exception {index + 1}: {exc['id']}[/bold]",
        border_style="magenta",
    )
    console.print(panel)


def print_resolution(result: dict) -> None:
    res = result["resolution"]
    classification = result["classification"]

    action_colors = {
        "approve_match": "green",
        "adjust_amount": "yellow",
        "escalate": "red",
        "reject": "red",
    }
    color = action_colors.get(res["action"], "white")

    status_colors = {
        "auto_approved": "green",
        "human_approved": "cyan",
        "human_overridden": "yellow",
        "pending_review": "yellow",
        "manual_review": "red",
    }
    status_color = status_colors.get(res["status"], "white")

    table = Table(title="Resolution", box=box.ROUNDED, border_style="green")
    table.add_column("Field", style="bold", width=20)
    table.add_column("Value", width=60)

    table.add_row("Classification", classification["category"])
    table.add_row("Action", f"[{color}]{res['action']}[/{color}]")
    table.add_row("Confidence", f"{res['confidence_score']:.2f}")
    table.add_row("Status", f"[{status_color}]{res['status']}[/{status_color}]")
    table.add_row("Reasoning", res["reasoning"])
    table.add_row("Evidence", "\n".join(res.get("evidence", [])) or "N/A")
    table.add_row("Tools Used", ", ".join(res.get("tools_consulted", [])) or "None")
    table.add_row("Agent Rounds", str(res.get("agent_rounds", 0)))
    table.add_row("Approved By", res.get("approved_by", "") or "N/A")

    console.print(table)

    cost_text = (
        f"Tokens: {result['total_tokens']['input']:,} in / {result['total_tokens']['output']:,} out | "
        f"Cost: ${result['total_cost_usd']:.4f} | "
        f"Time: {result['elapsed_seconds']:.1f}s"
    )
    console.print(f"  [dim]{cost_text}[/dim]\n")


def print_summary(results: list[dict]) -> None:
    total = len(results)
    auto = sum(1 for r in results if r["resolution"]["status"] == "auto_approved")
    human = sum(1 for r in results if r["resolution"]["status"] in ("human_approved", "human_overridden"))
    escalated = sum(1 for r in results if r["resolution"]["action"] == "escalate")

    total_input = sum(r["total_tokens"]["input"] for r in results)
    total_output = sum(r["total_tokens"]["output"] for r in results)
    total_cost = sum(r["total_cost_usd"] for r in results)
    total_time = sum(r["elapsed_seconds"] for r in results)

    summary_table = Table(title="Pipeline Summary", box=box.DOUBLE_EDGE, border_style="cyan")
    summary_table.add_column("Metric", style="bold")
    summary_table.add_column("Value", justify="right")

    summary_table.add_row("Total Processed", str(total))
    summary_table.add_row("Auto-Resolved", f"[green]{auto}[/green]")
    summary_table.add_row("Human-Reviewed", f"[cyan]{human}[/cyan]")
    summary_table.add_row("Escalated", f"[red]{escalated}[/red]")
    summary_table.add_row("", "")
    summary_table.add_row("Total Input Tokens", f"{total_input:,}")
    summary_table.add_row("Total Output Tokens", f"{total_output:,}")
    summary_table.add_row("Total Cost (USD)", f"${total_cost:.4f}")
    summary_table.add_row("Total Time", f"{total_time:.1f}s")
    summary_table.add_row("Avg Time / Exception", f"{total_time / total:.1f}s")

    console.print(summary_table)


async def run_demo() -> None:
    from pipeline.processor import ExceptionProcessor

    print_header()

    client = AsyncAnthropic()
    processor = ExceptionProcessor(client, prompt_version="v1", enable_hitl=True)

    exceptions = load_sample_exceptions()

    demo_indices = [0, 1, 6]
    demo_labels = [
        ("Easy", "3% discount — should auto-resolve"),
        ("Medium", "Small rounding difference — may need review"),
        ("Hard", "Large discrepancy — should escalate"),
    ]

    results = []

    for i, (idx, (label, desc)) in enumerate(zip(demo_indices, demo_labels)):
        exc = exceptions[idx]
        console.rule(f"[bold]{label}: {desc}[/bold]")
        print_exception_summary(exc, i)
        console.print()

        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            console=console,
        ) as progress:
            task = progress.add_task(f"Processing {exc['id']}...", total=None)
            result = await processor.process(exc)
            progress.update(task, completed=True)

        print_resolution(result)
        results.append(result)

    console.rule("[bold]Summary[/bold]")
    print_summary(results)
    console.print()

    choice = console.input("[bold]Run evaluation framework? (y/n): [/bold]").strip().lower()
    if choice == "y":
        await run_evaluation()


async def run_evaluation() -> None:
    from evaluation.evaluator import Evaluator

    console.print()
    console.rule("[bold]Evaluation Framework[/bold]")
    console.print()

    client = AsyncAnthropic()
    evaluator = Evaluator(client)

    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        console=console,
    ) as progress:
        task = progress.add_task("Running evaluation (this may take a few minutes)...", total=None)
        report = await evaluator.run()
        progress.update(task, completed=True)

    evaluator.print_report(report)


def main() -> None:
    try:
        asyncio.run(run_demo())
    except KeyboardInterrupt:
        console.print("\n[yellow]Interrupted by user[/yellow]")
        sys.exit(0)


if __name__ == "__main__":
    main()
