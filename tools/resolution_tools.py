import asyncio
import json
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent.parent / "data"

DISCOUNT_RULES: dict[str, dict] = {
    "V-200": {
        "vendor_id": "V-200",
        "vendor_name": "Acme Industries Pvt Ltd",
        "discount_type": "early_payment",
        "discount_percentage": 3.0,
        "discount_window_days": 10,
        "standard_terms": "Net 30",
        "effective_from": "2024-01-01",
        "notes": "3% discount if payment received within 10 days of invoice date",
    },
    "V-315": {
        "vendor_id": "V-315",
        "vendor_name": "Bharat Office Supplies",
        "discount_type": "none",
        "discount_percentage": 0.0,
        "standard_terms": "Net 15",
        "notes": "No discount agreement. Standard Net 15 terms.",
    },
    "V-118": {
        "vendor_id": "V-118",
        "vendor_name": "TechServe Solutions",
        "discount_type": "none",
        "discount_percentage": 0.0,
        "standard_terms": "Net 30",
        "notes": "No discount. Annual contracts billed at full amount.",
    },
    "V-290": {
        "vendor_id": "V-290",
        "vendor_name": "Patel & Sons Traders",
        "discount_type": "none",
        "discount_percentage": 0.0,
        "standard_terms": "Net 30",
        "late_payment_tolerance_days": 45,
        "notes": "No discount. Vendor has extended tolerance for delayed payments up to 45 days.",
    },
    "V-501": {
        "vendor_id": "V-501",
        "vendor_name": "GlobalTech Inc",
        "discount_type": "none",
        "discount_percentage": 0.0,
        "standard_terms": "Net 30",
        "currency": "USD",
        "accepted_exchange_rate_variance": 0.5,
        "notes": "International vendor. Invoices in USD, payment in INR at market rate. 0.5% FX variance tolerated.",
    },
    "V-330": {
        "vendor_id": "V-330",
        "vendor_name": "Rajesh Construction Co",
        "discount_type": "none",
        "discount_percentage": 0.0,
        "standard_terms": "Net 45",
        "notes": "No discount agreement on file. Milestone-based billing for construction projects.",
    },
    "V-422": {
        "vendor_id": "V-422",
        "vendor_name": "Sharma Logistics Ltd",
        "discount_type": "none",
        "discount_percentage": 0.0,
        "standard_terms": "Net 30",
        "notes": "Standard terms. Vendor has had recurring invoicing issues.",
    },
    "V-445": {
        "vendor_id": "V-445",
        "vendor_name": "Gupta Electronics",
        "discount_type": "none",
        "discount_percentage": 0.0,
        "standard_terms": "Net 30",
        "notes": "Standard terms. Payment history shows occasional delays.",
    },
}


def _load_resolution_history() -> list[dict]:
    path = DATA_DIR / "past_resolutions" / "resolution_history.json"
    with open(path) as f:
        return json.load(f)


async def lookup_discount_rules(vendor_id: str) -> dict:
    await asyncio.sleep(0.1)
    rules = DISCOUNT_RULES.get(vendor_id)
    if not rules:
        return {"vendor_id": vendor_id, "error": "No discount rules found for this vendor"}
    return rules


async def search_past_resolutions(query: str, exception_type: str) -> list[dict]:
    await asyncio.sleep(0.1)
    history = _load_resolution_history()
    results = [r for r in history if r.get("exception_type") == exception_type]

    query_lower = query.lower()
    scored = []
    for r in results:
        score = 0
        for word in query_lower.split():
            if word in r.get("reasoning", "").lower():
                score += 1
            if word in r.get("vendor_id", "").lower():
                score += 2
        scored.append((score, r))

    scored.sort(key=lambda x: x[0], reverse=True)
    return [r for _, r in scored[:5]]


async def flag_for_human_review(exception_id: str, reason: str) -> dict:
    await asyncio.sleep(0.1)
    return {
        "status": "flagged",
        "exception_id": exception_id,
        "reason": reason,
        "assigned_queue": "finance_review",
        "priority": "high",
    }
