import asyncio
from unittest.mock import AsyncMock, patch

import pytest

import anthropic
from pipeline.hitl_handler import HITLHandler
from pipeline.rate_limiter import with_retry


class TestHITLRouting:
    def setup_method(self):
        self.hitl = HITLHandler()

    def test_auto_approve_high_confidence_low_amount(self):
        exc = {"invoice_amount": 5000, "payment_amount": 4850}
        res = {"confidence_score": 0.95, "requires_human_review": False}
        assert self.hitl.route(exc, res) == "auto_approved"

    def test_pending_review_high_confidence_high_amount(self):
        exc = {"invoice_amount": 50000, "payment_amount": 48500}
        res = {"confidence_score": 0.95, "requires_human_review": False}
        assert self.hitl.route(exc, res) == "pending_review"

    def test_pending_review_medium_confidence(self):
        exc = {"invoice_amount": 5000, "payment_amount": 4950}
        res = {"confidence_score": 0.75, "requires_human_review": False}
        assert self.hitl.route(exc, res) == "pending_review"

    def test_manual_review_low_confidence(self):
        exc = {"invoice_amount": 5000, "payment_amount": 3000}
        res = {"confidence_score": 0.3, "requires_human_review": True}
        assert self.hitl.route(exc, res) == "manual_review"

    def test_requires_human_review_flag(self):
        exc = {"invoice_amount": 5000, "payment_amount": 4850}
        res = {"confidence_score": 0.95, "requires_human_review": True}
        assert self.hitl.route(exc, res) == "pending_review"


class TestRateLimiter:
    @pytest.mark.asyncio
    async def test_success_no_retry(self):
        call_count = 0

        @with_retry(max_retries=2, base_delay=0.01)
        async def succeeding_call():
            nonlocal call_count
            call_count += 1
            return "ok"

        result = await succeeding_call()
        assert result == "ok"
        assert call_count == 1

    @pytest.mark.asyncio
    async def test_retries_on_rate_limit(self):
        call_count = 0

        @with_retry(max_retries=2, base_delay=0.01)
        async def flaky_call():
            nonlocal call_count
            call_count += 1
            if call_count < 3:
                raise anthropic.RateLimitError(
                    message="rate limited",
                    response=AsyncMock(status_code=429, headers={}),
                    body=None,
                )
            return "ok"

        result = await flaky_call()
        assert result == "ok"
        assert call_count == 3

    @pytest.mark.asyncio
    async def test_no_retry_on_auth_error(self):
        @with_retry(max_retries=2, base_delay=0.01)
        async def auth_fail():
            raise anthropic.AuthenticationError(
                message="invalid key",
                response=AsyncMock(status_code=401, headers={}),
                body=None,
            )

        with pytest.raises(anthropic.AuthenticationError):
            await auth_fail()

    @pytest.mark.asyncio
    async def test_exhausts_retries(self):
        @with_retry(max_retries=1, base_delay=0.01)
        async def always_fail():
            raise anthropic.RateLimitError(
                message="rate limited",
                response=AsyncMock(status_code=429, headers={}),
                body=None,
            )

        with pytest.raises(anthropic.RateLimitError):
            await always_fail()
