Generate an audit entry for this resolved exception. Must be suitable for financial auditor review.

Risk: low (<₹10K routine), medium (₹10K-₹100K or ambiguous), high (>₹100K, override, missing docs, fraud risk).

Respond with ONLY JSON: {"audit_id": "AUD-{id}", "summary": "paragraph", "decision": "approved|rejected|escalated|adjusted", "risk_level": "low|medium|high", "reviewer": "system|human", "compliance_notes": "concerns or 'No compliance concerns identified'"}
