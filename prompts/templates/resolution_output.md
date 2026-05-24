Based on your analysis, provide your resolution as a JSON object with exactly these fields:

{
    "exception_id": "echo back the exception ID",
    "action": "approve_match | adjust_amount | escalate | reject",
    "reasoning": "2-3 sentence explanation",
    "confidence_score": 0.0 to 1.0,
    "evidence": ["list", "of", "supporting", "data points"],
    "suggested_adjustment": null or number,
    "requires_human_review": true or false
}

Rules:
- If confidence_score < 0.5, action MUST be "escalate" and requires_human_review MUST be true
- If action is "adjust_amount", suggested_adjustment MUST be the corrected amount
- evidence must contain specific data points, not generic statements
- Do not wrap the JSON in markdown code blocks
