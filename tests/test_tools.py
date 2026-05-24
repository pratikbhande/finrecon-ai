import pytest

from tools.transaction_tools import get_invoice, get_payment, get_vendor_history, _sanitize_for_llm
from tools.resolution_tools import lookup_discount_rules, search_past_resolutions, flag_for_human_review
from tools.audit_tools import log_resolution, fetch_audit_trail


class TestSanitization:
    def test_removes_sensitive_fields(self):
        data = {
            "name": "Test",
            "account_number": "1234567890",
            "routing_number": "ABCD",
            "amount": 1000,
        }
        result = _sanitize_for_llm(data)
        assert "account_number" not in result
        assert "routing_number" not in result
        assert result["name"] == "Test"
        assert result["amount"] == 1000

    def test_no_sensitive_fields_unchanged(self):
        data = {"name": "Test", "amount": 500}
        result = _sanitize_for_llm(data)
        assert result == data


class TestTransactionTools:
    @pytest.mark.asyncio
    async def test_get_invoice_found(self):
        result = await get_invoice("INV-2024-4892")
        assert result["invoice_id"] == "INV-2024-4892"
        assert result["amount"] == 50000.00
        assert "account_number" not in result

    @pytest.mark.asyncio
    async def test_get_invoice_not_found(self):
        result = await get_invoice("INV-NONEXISTENT")
        assert "error" in result

    @pytest.mark.asyncio
    async def test_get_payment_found(self):
        result = await get_payment("TXN-HDFC-20241108-445")
        assert result["amount"] == 48500.00
        assert "routing_number" not in result

    @pytest.mark.asyncio
    async def test_get_payment_not_found(self):
        result = await get_payment("TXN-FAKE")
        assert "error" in result

    @pytest.mark.asyncio
    async def test_get_vendor_history(self):
        result = await get_vendor_history("V-200", limit=3)
        assert result["vendor_id"] == "V-200"
        assert len(result["transactions"]) <= 3

    @pytest.mark.asyncio
    async def test_get_vendor_history_unknown(self):
        result = await get_vendor_history("V-999")
        assert result["transactions"] == []


class TestResolutionTools:
    @pytest.mark.asyncio
    async def test_lookup_discount_rules_found(self):
        result = await lookup_discount_rules("V-200")
        assert result["discount_percentage"] == 3.0
        assert result["discount_type"] == "early_payment"

    @pytest.mark.asyncio
    async def test_lookup_discount_rules_not_found(self):
        result = await lookup_discount_rules("V-999")
        assert "error" in result

    @pytest.mark.asyncio
    async def test_search_past_resolutions(self):
        results = await search_past_resolutions("discount", "amount_mismatch")
        assert isinstance(results, list)
        assert len(results) <= 5

    @pytest.mark.asyncio
    async def test_flag_for_human_review(self):
        result = await flag_for_human_review("EXC-001", "Large discrepancy")
        assert result["status"] == "flagged"
        assert result["exception_id"] == "EXC-001"


class TestAuditTools:
    @pytest.mark.asyncio
    async def test_log_and_fetch(self, tmp_path, monkeypatch):
        monkeypatch.setattr("tools.audit_tools.STORAGE_DIR", tmp_path)

        entry = {"exception_id": "EXC-001", "action": "approve_match"}
        await log_resolution(entry)

        trail = await fetch_audit_trail("EXC-001")
        assert len(trail) == 1
        assert trail[0]["exception_id"] == "EXC-001"

    @pytest.mark.asyncio
    async def test_fetch_empty(self, tmp_path, monkeypatch):
        monkeypatch.setattr("tools.audit_tools.STORAGE_DIR", tmp_path)
        trail = await fetch_audit_trail("EXC-NONEXISTENT")
        assert trail == []
