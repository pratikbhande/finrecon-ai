# finrecon-ai

Financial Reconciliation Exception Resolution System — a multi-agent AI pipeline that automatically classifies, resolves, and audits payment exceptions using Claude, with human-in-the-loop oversight and full audit trail generation.

## Architecture

```mermaid
flowchart TD
    A[Reconciliation Exception] --> B[Orchestrator Agent<br/>Claude Haiku]
    B --> C{Classification}
    C -->|amount_mismatch| D[Resolver Agent<br/>Claude Sonnet]
    C -->|missing_record| D
    C -->|duplicate_payment| D
    C -->|timing_difference| D
    C -->|currency_mismatch| D
    D -->|ReAct Loop| E[Tool Use]
    E -->|get_invoice| F[(Mock Data)]
    E -->|get_payment| F
    E -->|get_vendor_history| F
    E -->|lookup_discount_rules| F
    E -->|search_past_resolutions| F
    D --> G[Resolution Suggestion]
    G --> H[Confidence Agent<br/>Claude Sonnet]
    H --> I{Confidence Routing}
    I -->|≥ 0.9 & amount < ₹10K| J[Auto-Approve]
    I -->|0.6 - 0.89| K[Human Review]
    I -->|< 0.6| L[Full Manual Review]
    K --> M{Human Decision}
    M -->|Approve| N[Approved]
    M -->|Override| O[Overridden]
    M -->|Escalate| L
    J --> P[Auditor Agent<br/>Claude Sonnet]
    N --> P
    O --> P
    L --> P
    P --> Q[(Audit Log<br/>JSONL)]
```

## Features

- **Multi-agent orchestration**: Classifier → Specialist Resolver → Confidence Reviewer → Auditor — each agent with a dedicated persona and model selection
- **ReAct-pattern tool use**: Manual tool use loop with full control over the agent reasoning cycle — no `@beta_tool` decorator
- **6 financial tools**: Invoice lookup, payment retrieval, vendor history, discount rule checks, past resolution search (simulated RAG), and human review flagging
- **Human-in-the-loop workflows**: Confidence-based routing with auto-approve, human review, and full manual escalation paths
- **Prompt caching**: System prompts cached with `cache_control: ephemeral` to reduce cost on repeated calls
- **Business rule enforcement in code**: Pydantic validators enforce escalation on low confidence — defense in depth, not just prompt instructions
- **Evaluation framework**: Multi-prompt benchmarking with accuracy, false approve rate, consistency, and calibration metrics
- **Full audit trail**: Append-only JSONL audit log with AI suggestion, human decision, tools consulted, cost tracking, and compliance notes
- **Cost and token tracking**: Every API call tracked with input/output tokens, request IDs, and USD cost calculation
- **Production error handling**: Specific exception types with exponential backoff retry for transient errors, immediate raise for auth/validation errors
- **FastAPI REST layer**: POST /resolve, batch processing with semaphore concurrency, audit stats endpoint
- **Rich CLI demo**: Colored terminal output with tables, panels, progress spinners

## Tech Stack

- **Python 3.11+**
- **Anthropic SDK** (`AsyncAnthropic`) — async API calls with prompt caching
- **FastAPI** — REST API layer
- **Pydantic v2** — data models with validation and settings management
- **Rich** — terminal UI
- **Pytest + pytest-asyncio** — async test suite

## Quick Start

```bash
# Clone and install
git clone <repo-url>
cd finrecon-ai
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# Configure
cp .env.example .env
# Edit .env and set ANTHROPIC_API_KEY=sk-ant-...

# Run the demo
python main.py

# Run tests (no API key needed)
pytest -v

# Start the API server
uvicorn api.main:app --reload

# Docker
docker compose up --build
```

## Project Structure

```
config/          Settings via Pydantic BaseSettings, loaded from .env
prompts/system/  Agent personas as versioned .md files
prompts/templates/ Prompt templates with {variable} placeholders
agents/          BaseAgent (ReAct loop) + 4 specialist agents
tools/           6 async tools with mock data + sanitization
pipeline/        Rate limiter, streaming handler, HITL handler, processor
models/          Pydantic models — exception, resolution, audit entry
evaluation/      Benchmarking framework with ground truth test cases
data/            Mock exceptions, resolution history
storage/         Runtime audit log (JSONL, gitignored)
api/             FastAPI routes for resolve, batch, audit
tests/           Pytest suite — agents, tools, pipeline, evaluation
```

## Prompt Strategy

Prompts are stored as `.md` files in `prompts/system/` rather than hardcoded strings. This enables:

- **Version control**: Prompt changes are tracked in git diffs
- **A/B testing**: The evaluation framework runs multiple prompt versions against the same test set
- **Separation of concerns**: Prompt content is editable without touching Python code
- **Cache efficiency**: System prompts are loaded once and cached via Anthropic's `cache_control: ephemeral`

Each prompt includes explicit output schema, calibration guidelines, and tool usage instructions to maximize structured output reliability.

## Design Decisions

| Decision | Rationale |
|----------|-----------|
| **Manual tool loop** over `@beta_tool` | Full control over the ReAct cycle — log each tool call, handle errors per-tool, track rounds, enforce max iterations |
| **Haiku for classification, Sonnet for resolution** | Classifier needs speed and low cost (single label output). Resolver needs reasoning depth. ~10x cost difference per call |
| **`temperature=0`** everywhere | Financial context demands deterministic, reproducible outputs. Consistency > creativity |
| **Prompt caching** | System prompts are identical across calls. Caching reduces input token costs by up to 90% on repeated invocations |
| **Business rules in code, not just prompts** | Pydantic validators enforce `confidence < 0.5 → escalate`. Prompts can hallucinate; code cannot. Defense in depth |
| **Separate classifier + specialist agents** | Modularity — swap resolvers per exception type. Cost — classifier is cheap Haiku call. Quality — specialist prompts are focused |
| **Pydantic models** | Data contracts between agents. Validation at model level catches malformed AI output before it propagates |
| **Async everywhere** | Production financial systems process exceptions in batches. `asyncio.Semaphore` controls concurrency |

## Evaluation

The evaluation framework (`evaluation/evaluator.py`) benchmarks prompt versions against 10 ground truth test cases:

- **Accuracy**: Percentage of correct action predictions
- **False Approve Rate**: AI approved when it should have escalated — the critical financial safety metric
- **Consistency**: Same input → same output across multiple runs (determinism check)
- **Calibration**: Are confidence scores well-calibrated against expected ranges?
- **Cost & Latency**: Average token cost and response time per resolution

Run with: `python main.py` → select "y" at the evaluation prompt.

## HITL Workflow

```
Resolution Generated
        │
        ▼
┌─────────────────┐
│ Confidence Check │
└────────┬────────┘
         │
    ┌────┴─────┬──────────┐
    ▼          ▼          ▼
 ≥ 0.9     0.6-0.89    < 0.6
 & < ₹10K
    │          │          │
    ▼          ▼          ▼
Auto-Approve  Human     Full Manual
              Review    Review
              │
         ┌────┴────┐
         ▼         ▼
      Approve   Override/
                Escalate
```

## License

MIT
