Review this resolution's confidence score. Evaluate 5 factors (0.0-1.0 each):

- evidence_quality (0.25 weight): Were source docs retrieved and verified?
- pattern_match (0.20): Matches known vendor patterns?
- rule_compliance (0.25): Follows financial rules (discounts, FX, aging)?
- historical_precedent (0.15): Similar past resolutions exist?
- data_completeness (0.15): All required fields present?

Respond with ONLY JSON: {"factors": {"evidence_quality": {"score": N, "reason": "..."}, "pattern_match": {"score": N, "reason": "..."}, "rule_compliance": {"score": N, "reason": "..."}, "historical_precedent": {"score": N, "reason": "..."}, "data_completeness": {"score": N, "reason": "..."}}, "adjusted_confidence": N, "flags": [], "adjustment_reason": "..."}

adjusted_confidence = weighted average of factor scores.
