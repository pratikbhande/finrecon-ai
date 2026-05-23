# FinRecon AI — Full Rebuild Design Spec

Interview-grade financial reconciliation exception resolution system for Codvo.ai AI/ML Engineer role.

---

## 1. Architecture Overview

```
┌─────────────────────────────────────────────────────────────────┐
│                        FRONTEND (Vanilla JS)                     │
│  ┌──────────────────────┐  ┌──────────────────────────────────┐  │
│  │   User Dashboard     │  │   Developer Console              │  │
│  │   - Exception list   │  │   - Pipeline traces              │  │
│  │   - Submit custom    │  │   - Agent step details           │  │
│  │   - Pipeline stepper │  │   - Confidence breakdowns        │  │
│  │   - HITL review card │  │   - HITL decision log            │  │
│  │   - Resolution view  │  │   - Cost dashboard               │  │
│  │                      │  │   - Evaluation runner            │  │
│  │                      │  │   - PII redaction log            │  │
│  └──────────┬───────────┘  └──────────────┬───────────────────┘  │
│             │         WebSocket            │                     │
└─────────────┼──────────────────────────────┼─────────────────────┘
              │                              │
┌─────────────┴──────────────────────────────┴─────────────────────┐
│                     FASTAPI BACKEND                               │
│                                                                   │
│  ┌─────────────┐  ┌──────────────┐  ┌──────────────────────────┐ │
│  │ WebSocket   │  │ REST API     │  │ Pipeline Engine          │ │
│  │ Manager     │  │ /exceptions  │  │                          │ │
│  │ - progress  │  │ /audit       │  │ Orchestrator (Haiku)     │ │
│  │ - HITL      │  │ /traces      │  │   ↓                     │ │
│  │ - streaming │  │ /eval        │  │ Resolver (Sonnet+Think)  │ │
│  │             │  │ /stats       │  │   ↓                     │ │
│  └─────────────┘  └──────────────┘  │ Confidence (Sonnet)     │ │
│                                      │   ↓                     │ │
│  ┌─────────────┐  ┌──────────────┐  │ HITL Gate (<0.9 blocks) │ │
│  │ Trace       │  │ SQLite DB    │  │   ↓                     │ │
│  │ Collector   │  │ - traces     │  │ Auditor (Sonnet)        │ │
│  │ - trace_id  │  │ - audit_log  │  └──────────────────────────┘ │
│  │ - per-step  │  │ - hitl_log   │                               │
│  │ - PII log   │  │ - eval_runs  │  ┌──────────────────────────┐ │
│  └─────────────┘  └──────────────┘  │ Prompt Manager           │ │
│                                      │ - versioned .md files   │ │
│                                      │ - v1/v2 switching       │ │
│                                      └──────────────────────────┘ │
└───────────────────────────────────────────────────────────────────┘
```

## 2. Pipeline Steps (with trace logging)

Every pipeline run gets a `trace_id` (UUID). Each step emits a `TraceStep` record:

| Step | Agent | Model | What Happens | Logged |
|------|-------|-------|--------------|--------|
| 1. Classify | Orchestrator | Haiku | Categorizes exception type | category, tokens, latency, request_id |
| 2. Resolve | Resolver | Sonnet (extended thinking) | Agentic tool-use loop, structured output via tool | thinking text, tool calls (name, input, output), final resolution, tokens, rounds, latency |
| 3. Confidence Review | Confidence | Sonnet | Multi-factor confidence breakdown | original score, adjusted score, factor breakdown, flags, tokens |
| 4. HITL Gate | System | N/A | Routes based on confidence (<0.9 → human) | routing decision, threshold used, whether blocked |
| 5. Human Review | Human | N/A | If blocked: WebSocket pushes review card, waits | human decision, action, notes, response time |
| 6. Audit | Auditor | Sonnet | Generates compliance audit entry | audit summary, risk level, compliance notes, tokens |

## 3. HITL — Human-in-the-Loop

### Routing Rule
- Confidence >= 0.9 AND amount < 10,000 AND not flagged → `auto_approved`
- Confidence < 0.9 OR amount >= 10,000 OR flagged → `pending_review` (pipeline blocks)

### WebSocket Flow
```
Server → Client:  {"type": "hitl_review_required", "trace_id": "...", "exception": {...}, "ai_suggestion": {...}, "confidence_breakdown": {...}}
Client → Server:  {"type": "hitl_decision", "trace_id": "...", "decision": "approved|overridden|escalated", "action": "approve_match|adjust_amount|reject|escalate", "notes": "...", "reviewer_name": "..."}
Server → Client:  {"type": "hitl_acknowledged", "trace_id": "...", "pipeline_resumed": true}
```

### What the Review Card Shows
- Exception details (invoice, payment, vendor, difference)
- AI suggested action + reasoning + evidence
- Multi-factor confidence breakdown (visual bars)
- Historical precedent (similar past resolutions)
- Three buttons: Approve / Override (with action picker) / Escalate

## 4. Multi-Factor Confidence Scoring

The confidence agent returns a breakdown, not a single number:

```json
{
  "factors": {
    "evidence_quality": {"score": 0.9, "reason": "Invoice and payment records found and verified"},
    "pattern_match": {"score": 0.8, "reason": "Vendor V-200 has 5 prior early-payment discounts at 3%"},
    "rule_compliance": {"score": 0.95, "reason": "Discount within agreed 3% / 10-day window"},
    "historical_precedent": {"score": 0.85, "reason": "4/5 similar exceptions auto-approved"},
    "data_completeness": {"score": 1.0, "reason": "All required fields present"}
  },
  "weights": {
    "evidence_quality": 0.25,
    "pattern_match": 0.20,
    "rule_compliance": 0.25,
    "historical_precedent": 0.15,
    "data_completeness": 0.15
  },
  "adjusted_confidence": 0.90,
  "flags": [],
  "adjustment_reason": "Strong evidence across all factors"
}
```

Displayed as horizontal bars on both User Dashboard and Developer Console.

## 5. Extended Thinking (Resolver Agent)

The Resolver agent uses Claude's `thinking` parameter:

```python
response = await client.messages.create(
    model="claude-sonnet-4-20250514",
    max_tokens=16000,
    thinking={
        "type": "enabled",
        "budget_tokens": 10000
    },
    ...
)
```

- The `thinking` blocks are captured in the trace (visible on Developer Console)
- Shows the model's chain-of-thought reasoning: how it analyzed the exception, why it chose certain tools, how it weighted evidence
- User Dashboard does NOT show thinking (too technical) — only Developer Console

## 6. Structured Output via Tool Use (Resolver)

Instead of asking Claude to return JSON in text, define a `submit_resolution` tool:

```python
{
    "name": "submit_resolution",
    "description": "Submit the final resolution for this exception after completing analysis.",
    "input_schema": {
        "type": "object",
        "properties": {
            "exception_id": {"type": "string"},
            "action": {"type": "string", "enum": ["approve_match", "adjust_amount", "escalate", "reject"]},
            "reasoning": {"type": "string", "description": "Detailed explanation of why this action was chosen"},
            "confidence_score": {"type": "number", "minimum": 0, "maximum": 1},
            "evidence": {"type": "array", "items": {"type": "string"}},
            "suggested_adjustment": {"type": "number", "description": "If action is adjust_amount, the corrected amount"},
            "requires_human_review": {"type": "boolean"}
        },
        "required": ["exception_id", "action", "reasoning", "confidence_score", "evidence", "requires_human_review"]
    }
}
```

When the model calls `submit_resolution`, we extract the structured data directly — no JSON parsing, no regex. Guaranteed schema compliance.

## 7. Prompt Management

### File Structure
```
prompts/
├── system/
│   ├── v1/
│   │   ├── orchestrator_system.md
│   │   ├── resolver_system.md
│   │   ├── confidence_system.md
│   │   └── auditor_system.md
│   └── v2/
│       ├── orchestrator_system.md
│       ├── resolver_system.md
│       ├── confidence_system.md
│       └── auditor_system.md
└── templates/
    ├── exception_analysis.md
    └── resolution_output.md
```

### Prompt Version Switching
- Config setting: `prompt_version: "v1"` or `"v2"`
- Each trace records which prompt version was used
- Developer Console shows prompt version per trace
- Prompts are rich with financial domain knowledge (discount calculations, FX tolerance, duplicate detection logic, aging analysis)

## 8. Observability — End-to-End Tracing

### Trace Structure
```json
{
  "trace_id": "trc_a1b2c3d4",
  "exception_id": "EXC-2024-001",
  "started_at": "2026-05-23T10:30:00Z",
  "completed_at": "2026-05-23T10:30:12Z",
  "prompt_version": "v1",
  "total_tokens": {"input": 4200, "output": 1800},
  "total_cost_usd": 0.0396,
  "final_status": "human_approved",
  "steps": [
    {
      "step": 1,
      "agent": "orchestrator",
      "model": "claude-haiku-4-5-20251001",
      "started_at": "...",
      "completed_at": "...",
      "latency_ms": 820,
      "input_tokens": 450,
      "output_tokens": 12,
      "request_id": "req_...",
      "result": {"category": "amount_mismatch"},
      "error": null
    },
    {
      "step": 2,
      "agent": "resolver",
      "model": "claude-sonnet-4-20250514",
      "started_at": "...",
      "completed_at": "...",
      "latency_ms": 5200,
      "input_tokens": 2800,
      "output_tokens": 1200,
      "request_id": "req_...",
      "thinking_text": "Let me analyze this exception...",
      "tool_calls": [
        {"tool": "get_invoice", "input": {"invoice_id": "INV-2024-4892"}, "output": {"amount": 50000, "...": "..."}, "latency_ms": 105},
        {"tool": "lookup_discount_rules", "input": {"vendor_id": "V-200"}, "output": {"discount_percentage": 3.0, "...": "..."}, "latency_ms": 102}
      ],
      "rounds": 2,
      "result": {"action": "approve_match", "confidence_score": 0.92, "...": "..."},
      "pii_fields_redacted": ["account_number", "routing_number"],
      "error": null
    },
    {
      "step": 3,
      "agent": "confidence",
      "model": "claude-sonnet-4-20250514",
      "latency_ms": 1800,
      "result": {
        "factors": {"evidence_quality": 0.9, "pattern_match": 0.85, "...": "..."},
        "adjusted_confidence": 0.90
      }
    },
    {
      "step": 4,
      "agent": "hitl_gate",
      "routing": "auto_approved",
      "threshold_used": 0.9,
      "confidence_was": 0.90,
      "blocked": false
    },
    {
      "step": 5,
      "agent": "auditor",
      "model": "claude-sonnet-4-20250514",
      "latency_ms": 1500,
      "result": {"risk_level": "low", "compliance_notes": "...", "summary": "..."}
    }
  ]
}
```

## 9. PII Redaction Visibility

Before any data is sent to Claude, sensitive fields are stripped. The trace logs which fields were redacted:

```python
SENSITIVE_FIELDS = {"account_number", "routing_number", "ssn", "pan_number", "aadhaar", "bank_account"}
```

Developer Console shows per-step: "PII Redacted: account_number, routing_number" — demonstrates compliance awareness.

## 10. Evaluation Dashboard

### Built into Developer Console as a tab
- **Run Benchmarks**: Process test exceptions with known correct answers
- **Metrics**: Accuracy, Precision, Recall, F1 per exception type
- **Per-prompt-version comparison**: Run same benchmark with v1 vs v2 prompts
- **Cost per benchmark run**: Total tokens, total cost

### Test exceptions (expanded from current 10):
The existing `evaluation/benchmarks/test_exceptions.json` already has ground truth. We surface this in the UI.

## 11. Graceful Degradation

When an agent fails, the pipeline doesn't crash — it degrades visibly:

| Failure | Fallback | Visible In UI |
|---------|----------|---------------|
| Orchestrator rate limited | Default to `amount_mismatch` | Yellow warning badge on step |
| Resolver timeout | Escalate with confidence 0.0 | Red error badge, auto-escalate |
| Confidence agent fails | Use resolver's original score | Orange "fallback" badge |
| Auditor fails | Template-based audit entry | Orange "fallback" badge |
| WebSocket disconnect | Retry with exponential backoff | Reconnection indicator |

Each degradation is logged in the trace with the fallback path taken.

## 12. Cost Dashboard (Developer Console)

| Metric | Source |
|--------|--------|
| Cost per exception (avg, min, max) | Aggregated from traces |
| Cost per agent | Per-step token tracking |
| Haiku vs Sonnet cost split | Model-level breakdown |
| Prompt cache hit rate | From Anthropic response headers (cache_creation_input_tokens, cache_read_input_tokens) |
| Total spend this session | Running total |
| Token efficiency | Output tokens / input tokens ratio |

## 13. SQLite Schema

```sql
CREATE TABLE traces (
    trace_id TEXT PRIMARY KEY,
    exception_id TEXT NOT NULL,
    started_at TEXT NOT NULL,
    completed_at TEXT,
    prompt_version TEXT NOT NULL,
    total_input_tokens INTEGER DEFAULT 0,
    total_output_tokens INTEGER DEFAULT 0,
    total_cost_usd REAL DEFAULT 0.0,
    final_status TEXT,
    final_action TEXT,
    final_confidence REAL,
    exception_data JSON NOT NULL,
    created_at TEXT DEFAULT (datetime('now'))
);

CREATE TABLE trace_steps (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    trace_id TEXT NOT NULL REFERENCES traces(trace_id),
    step_number INTEGER NOT NULL,
    agent_name TEXT NOT NULL,
    model TEXT,
    started_at TEXT,
    completed_at TEXT,
    latency_ms INTEGER,
    input_tokens INTEGER DEFAULT 0,
    output_tokens INTEGER DEFAULT 0,
    cache_creation_tokens INTEGER DEFAULT 0,
    cache_read_tokens INTEGER DEFAULT 0,
    request_id TEXT,
    thinking_text TEXT,
    tool_calls JSON,
    result JSON,
    pii_fields_redacted JSON,
    error TEXT,
    is_fallback BOOLEAN DEFAULT FALSE,
    fallback_reason TEXT
);

CREATE TABLE hitl_decisions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    trace_id TEXT NOT NULL REFERENCES traces(trace_id),
    exception_id TEXT NOT NULL,
    ai_suggested_action TEXT NOT NULL,
    ai_confidence REAL NOT NULL,
    confidence_breakdown JSON,
    human_decision TEXT NOT NULL,
    human_action TEXT,
    human_notes TEXT,
    reviewer_name TEXT DEFAULT 'reviewer',
    response_time_ms INTEGER,
    created_at TEXT DEFAULT (datetime('now'))
);

CREATE TABLE audit_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    trace_id TEXT NOT NULL REFERENCES traces(trace_id),
    exception_id TEXT NOT NULL,
    audit_id TEXT NOT NULL,
    summary TEXT,
    decision TEXT,
    risk_level TEXT,
    reviewer TEXT,
    ai_suggestion JSON,
    human_decision JSON,
    compliance_notes TEXT,
    model_version TEXT,
    prompt_version TEXT,
    tokens_used JSON,
    cost_usd REAL,
    created_at TEXT DEFAULT (datetime('now'))
);

CREATE TABLE eval_runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id TEXT NOT NULL,
    prompt_version TEXT NOT NULL,
    started_at TEXT,
    completed_at TEXT,
    total_exceptions INTEGER,
    accuracy REAL,
    precision_score REAL,
    recall REAL,
    f1 REAL,
    avg_confidence REAL,
    total_cost_usd REAL,
    results JSON,
    created_at TEXT DEFAULT (datetime('now'))
);
```

## 14. Frontend — Two Pages

### Page 1: User Dashboard (`/`)

**Layout:**
```
┌────────────────────────────────────────────────────────────┐
│  [FinRecon AI]              [Dashboard] [Developer Console]│
├────────────────────────────────────────────────────────────┤
│                                                            │
│  ┌─ Exception Input ─────────────────────────────────────┐ │
│  │  [Select from samples ▼]  OR  [Enter Custom Data]     │ │
│  │  ┌─────────────────────────────────────────────────┐  │ │
│  │  │ Invoice ID: INV-2024-4892                       │  │ │
│  │  │ Amount: ₹50,000  Payment: ₹48,500              │  │ │
│  │  │ Vendor: Acme Industries   Terms: Net 30/3%      │  │ │
│  │  └─────────────────────────────────────────────────┘  │ │
│  │                              [Process Exception]      │ │
│  └───────────────────────────────────────────────────────┘ │
│                                                            │
│  ┌─ Pipeline Progress ───────────────────────────────────┐ │
│  │  ● Classify  →  ◐ Resolve  →  ○ Confidence  →       │ │
│  │  ○ Review  →  ○ Audit                                 │ │
│  └───────────────────────────────────────────────────────┘ │
│                                                            │
│  ┌─ HITL Review Card (appears when needed) ──────────────┐ │
│  │  AI Suggests: approve_match (0.72)                    │ │
│  │  Reasoning: Early payment discount of 3%...           │ │
│  │  ┌─ Confidence Breakdown ─────────────────────────┐   │ │
│  │  │ Evidence Quality   ████████░░ 0.80              │   │ │
│  │  │ Pattern Match      █████████░ 0.90              │   │ │
│  │  │ Rule Compliance    ██████░░░░ 0.60              │   │ │
│  │  │ Historical Prec.   ███████░░░ 0.70              │   │ │
│  │  │ Data Completeness  ██████████ 1.00              │   │ │
│  │  └────────────────────────────────────────────────┘   │ │
│  │  [✓ Approve]  [✎ Override]  [⚠ Escalate]             │ │
│  └───────────────────────────────────────────────────────┘ │
│                                                            │
│  ┌─ Resolution Result ───────────────────────────────────┐ │
│  │  Status: human_approved    Action: approve_match      │ │
│  │  Confidence: 0.72          Cost: $0.04                │ │
│  │  Reasoning: ...                                       │ │
│  └───────────────────────────────────────────────────────┘ │
│                                                            │
│  ┌─ Recent Resolutions ──────────────────────────────────┐ │
│  │  EXC-001  approve_match   0.92  auto     $0.03       │ │
│  │  EXC-002  adjust_amount   0.72  human    $0.04       │ │
│  │  EXC-007  escalate        0.45  human    $0.05       │ │
│  └───────────────────────────────────────────────────────┘ │
└────────────────────────────────────────────────────────────┘
```

### Page 2: Developer Console (`/developer`)

**Tabs:** Traces | Audit Log | Evaluation | Cost Dashboard

**Traces Tab:**
- List of all pipeline traces (trace_id, exception_id, status, confidence, cost, time)
- Click to expand → shows every step with full detail
- Per-step: agent name, model, tokens, latency, tool calls, thinking text, PII redacted, errors/fallbacks

**Audit Log Tab:**
- Chronological audit entries
- Filter by: exception type, risk level, reviewer (system/human), date range
- Each entry: summary, decision, risk level, compliance notes

**Evaluation Tab:**
- Run benchmark button (processes test suite)
- Results table: exception_id, expected action, actual action, match, confidence
- Aggregate metrics: accuracy, precision, recall, F1
- Prompt version comparison chart

**Cost Dashboard Tab:**
- Total spend, avg cost per exception
- Cost breakdown by agent (pie chart)
- Haiku vs Sonnet split
- Cache hit rate
- Token usage over time

## 15. API Routes (Final)

### REST
- `GET /api/health` — health check
- `GET /api/exceptions/samples` — list sample exceptions
- `POST /api/exceptions/resolve` — start processing (returns trace_id, actual processing via WebSocket)
- `GET /api/traces` — list all traces (paginated)
- `GET /api/traces/{trace_id}` — full trace with steps
- `GET /api/audit` — list audit entries (filterable)
- `GET /api/audit/{exception_id}` — audit trail for specific exception
- `GET /api/stats/summary` — aggregate stats
- `GET /api/stats/cost` — cost dashboard data
- `POST /api/eval/run` — trigger evaluation run
- `GET /api/eval/results` — list evaluation results
- `GET /api/config/prompts` — list available prompt versions

### WebSocket
- `WS /ws/pipeline` — bidirectional pipeline connection
  - Server sends: `step_started`, `step_completed`, `tool_called`, `hitl_review_required`, `hitl_acknowledged`, `pipeline_completed`, `error`
  - Client sends: `hitl_decision`, `cancel`

## 16. File Structure (Final)

```
finrecon-ai/
├── api/
│   ├── main.py              # FastAPI app + CORS + WebSocket
│   ├── routes/
│   │   ├── exceptions.py     # Exception processing endpoints
│   │   ├── audit.py          # Audit trail endpoints
│   │   ├── traces.py         # Trace/observability endpoints
│   │   ├── eval.py           # Evaluation endpoints
│   │   └── stats.py          # Stats/cost endpoints
│   └── websocket.py          # WebSocket manager + HITL handler
├── agents/
│   ├── base_agent.py         # Base with trace logging
│   ├── orchestrator_agent.py # Haiku classifier
│   ├── resolver_agent.py     # Sonnet + extended thinking + structured output
│   ├── confidence_agent.py   # Multi-factor confidence
│   └── auditor_agent.py      # Audit entry generator
├── pipeline/
│   ├── processor.py          # Pipeline engine with trace collection
│   ├── hitl_handler.py       # HITL routing + WebSocket blocking
│   ├── rate_limiter.py       # Retry + backoff
│   └── trace_collector.py    # Trace step collection + DB writes
├── models/
│   ├── exception_model.py
│   ├── resolution_model.py
│   ├── audit_model.py
│   └── trace_model.py        # TraceStep, Trace, ConfidenceBreakdown models
├── tools/
│   ├── registry.py
│   ├── transaction_tools.py
│   ├── resolution_tools.py
│   └── audit_tools.py
├── prompts/
│   ├── system/
│   │   ├── v1/               # Version 1 prompts
│   │   └── v2/               # Version 2 prompts (improved)
│   └── templates/
├── storage/
│   └── finrecon.db           # SQLite database
├── evaluation/
│   ├── evaluator.py
│   ├── metrics.py
│   └── benchmarks/
├── frontend/
│   ├── index.html            # Single HTML file with both pages
│   ├── css/
│   │   └── styles.css        # Dark theme dashboard styles
│   └── js/
│       ├── app.js            # Main app, routing, WebSocket
│       ├── dashboard.js      # User dashboard page
│       ├── developer.js      # Developer console page
│       └── components.js     # Shared UI components (stepper, confidence bars, cards)
├── config/
│   └── settings.py
├── db/
│   └── database.py           # SQLite connection + schema init
├── data/
│   ├── exceptions/
│   │   └── sample_exceptions.json  # Expanded realistic data
│   └── past_resolutions/
├── tests/
├── main.py                   # CLI entry point (kept for reference)
├── requirements.txt
└── README.md
```

## 17. Tech Decisions

| Decision | Choice | Why |
|----------|--------|-----|
| Frontend framework | Vanilla JS | JD says Python focus; keep FE simple, no build step |
| CSS | Custom dark theme | No Tailwind/Bootstrap — full control, fintech look |
| Backend | FastAPI | Async-native, WebSocket support, Pydantic integration |
| LLM SDK | Anthropic Python SDK | Direct requirement from JD |
| Database | SQLite via aiosqlite | Zero-config, async, queryable, single-file |
| Real-time | WebSocket (native) | Bidirectional for HITL + streaming |
| Resolver model | Sonnet with extended thinking | Shows deep SDK knowledge |
| Classifier model | Haiku | Cost optimization — cheap for simple classification |
| Structured output | Tool use (submit_resolution) | No JSON parsing hacks |
| Prompt storage | Versioned .md files | Configurable, auditable, version-tracked |
