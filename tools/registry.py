from typing import Any, Callable, Coroutine

from tools.transaction_tools import get_invoice, get_payment, get_vendor_history
from tools.resolution_tools import lookup_discount_rules, search_past_resolutions, flag_for_human_review
from tools.audit_tools import log_resolution, fetch_audit_trail


TOOL_DEFINITIONS: list[dict] = [
    {
        "name": "get_invoice",
        "description": "Retrieve invoice details by invoice ID from the accounting system.",
        "input_schema": {
            "type": "object",
            "properties": {
                "invoice_id": {
                    "type": "string",
                    "description": "The invoice ID, e.g. INV-2024-4892",
                }
            },
            "required": ["invoice_id"],
        },
    },
    {
        "name": "get_payment",
        "description": "Retrieve payment details by transaction reference from the banking system.",
        "input_schema": {
            "type": "object",
            "properties": {
                "transaction_ref": {
                    "type": "string",
                    "description": "The transaction reference, e.g. TXN-HDFC-20241108-445",
                }
            },
            "required": ["transaction_ref"],
        },
    },
    {
        "name": "get_vendor_history",
        "description": "Retrieve past transaction history for a vendor to identify patterns.",
        "input_schema": {
            "type": "object",
            "properties": {
                "vendor_id": {
                    "type": "string",
                    "description": "The vendor ID, e.g. V-200",
                },
                "limit": {
                    "type": "integer",
                    "description": "Maximum number of past transactions to return (default 5)",
                    "default": 5,
                },
            },
            "required": ["vendor_id"],
        },
    },
    {
        "name": "lookup_discount_rules",
        "description": "Look up discount agreements and payment terms for a vendor.",
        "input_schema": {
            "type": "object",
            "properties": {
                "vendor_id": {
                    "type": "string",
                    "description": "The vendor ID, e.g. V-200",
                }
            },
            "required": ["vendor_id"],
        },
    },
    {
        "name": "search_past_resolutions",
        "description": "Search past resolution records for similar exceptions. Useful for finding precedent.",
        "input_schema": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "Search query describing the exception pattern",
                },
                "exception_type": {
                    "type": "string",
                    "description": "The exception category to filter by",
                    "enum": [
                        "amount_mismatch",
                        "missing_record",
                        "duplicate_payment",
                        "timing_difference",
                        "currency_mismatch",
                    ],
                },
            },
            "required": ["query", "exception_type"],
        },
    },
    {
        "name": "flag_for_human_review",
        "description": "Flag an exception for human review when automated resolution is insufficient.",
        "input_schema": {
            "type": "object",
            "properties": {
                "exception_id": {
                    "type": "string",
                    "description": "The exception ID to flag",
                },
                "reason": {
                    "type": "string",
                    "description": "Reason for flagging — why automated resolution is insufficient",
                },
            },
            "required": ["exception_id", "reason"],
        },
    },
    {
        "name": "submit_resolution",
        "description": "Submit the final resolution for this exception after completing your analysis. Call this tool ONCE when you have gathered enough evidence and determined the correct action.",
        "input_schema": {
            "type": "object",
            "properties": {
                "exception_id": {"type": "string", "description": "The exception ID being resolved"},
                "action": {
                    "type": "string",
                    "enum": ["approve_match", "adjust_amount", "escalate", "reject"],
                    "description": "The resolution action",
                },
                "reasoning": {
                    "type": "string",
                    "description": "2-3 sentence explanation citing specific evidence",
                },
                "confidence_score": {
                    "type": "number",
                    "minimum": 0,
                    "maximum": 1,
                    "description": "How confident you are in this resolution",
                },
                "evidence": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Specific data points supporting the resolution",
                },
                "suggested_adjustment": {
                    "type": "number",
                    "description": "If action is adjust_amount, the corrected amount. Null otherwise.",
                },
                "requires_human_review": {
                    "type": "boolean",
                    "description": "Whether this needs human oversight",
                },
            },
            "required": ["exception_id", "action", "reasoning", "confidence_score", "evidence", "requires_human_review"],
        },
    },
]

TOOL_HANDLERS: dict[str, Callable[..., Coroutine[Any, Any, Any]]] = {
    "get_invoice": get_invoice,
    "get_payment": get_payment,
    "get_vendor_history": get_vendor_history,
    "lookup_discount_rules": lookup_discount_rules,
    "search_past_resolutions": search_past_resolutions,
    "flag_for_human_review": flag_for_human_review,
    "log_resolution": log_resolution,
    "fetch_audit_trail": fetch_audit_trail,
}


async def _submit_resolution_noop(**kwargs):
    return {"status": "received"}

TOOL_HANDLERS["submit_resolution"] = _submit_resolution_noop


class ToolRegistry:
    def __init__(self) -> None:
        self.definitions = TOOL_DEFINITIONS
        self.handlers = TOOL_HANDLERS

    def get_resolver_tools(self) -> list[dict]:
        return [t for t in self.definitions if t["name"] != "flag_for_human_review"]

    def get_all_tools(self) -> list[dict]:
        return list(self.definitions)

    def get_handler(self, name: str) -> Callable[..., Coroutine[Any, Any, Any]]:
        if name not in self.handlers:
            raise KeyError(f"Unknown tool: {name}")
        return self.handlers[name]
