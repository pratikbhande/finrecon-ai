import pytest


@pytest.fixture
def sample_exception() -> dict:
    return {
        "id": "EXC-TEST-001",
        "invoice_id": "INV-2024-4892",
        "invoice_amount": 50000.00,
        "payment_amount": 48500.00,
        "currency": "INR",
        "vendor_id": "V-200",
        "vendor_name": "Acme Industries Pvt Ltd",
        "invoice_date": "2024-11-01",
        "payment_date": "2024-11-08",
        "payment_terms": "Net 30/3% early payment discount",
        "transaction_ref": "TXN-HDFC-20241108-445",
        "metadata": {},
    }


@pytest.fixture
def sample_resolution() -> dict:
    return {
        "exception_id": "EXC-TEST-001",
        "action": "approve_match",
        "reasoning": "3% early payment discount matches vendor agreement.",
        "confidence_score": 0.93,
        "evidence": ["3% discount matches agreement", "Payment within window"],
        "suggested_adjustment": None,
        "requires_human_review": False,
        "tools_consulted": ["get_invoice", "lookup_discount_rules"],
        "total_tokens": {"input": 500, "output": 200},
        "agent_rounds": 2,
        "request_id": "req_test_123",
    }
