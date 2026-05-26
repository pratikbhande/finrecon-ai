import aiosqlite
from pathlib import Path

from config.settings import settings

_db: aiosqlite.Connection | None = None

SCHEMA = """
CREATE TABLE IF NOT EXISTS traces (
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

CREATE TABLE IF NOT EXISTS trace_steps (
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
    cost_usd REAL DEFAULT 0.0,
    is_fallback BOOLEAN DEFAULT FALSE,
    fallback_reason TEXT
);

CREATE TABLE IF NOT EXISTS hitl_decisions (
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

CREATE TABLE IF NOT EXISTS audit_log (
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

CREATE TABLE IF NOT EXISTS eval_runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id TEXT NOT NULL,
    prompt_version TEXT NOT NULL,
    started_at TEXT,
    completed_at TEXT,
    total_exceptions INTEGER,
    accuracy REAL,
    precision_score REAL,
    recall_score REAL,
    f1 REAL,
    avg_confidence REAL,
    total_cost_usd REAL,
    results JSON,
    created_at TEXT DEFAULT (datetime('now'))
);
"""


async def init_db() -> None:
    global _db
    settings.storage_dir.mkdir(parents=True, exist_ok=True)
    _db = await aiosqlite.connect(str(settings.db_path))
    _db.row_factory = aiosqlite.Row
    await _db.executescript(SCHEMA)
    await _db.commit()


async def get_db() -> aiosqlite.Connection:
    global _db
    if _db is None:
        await init_db()
    return _db


async def close_db() -> None:
    global _db
    if _db is not None:
        await _db.close()
        _db = None
