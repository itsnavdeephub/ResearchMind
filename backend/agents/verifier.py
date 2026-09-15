class VerifierAgent:
    """Check whether the retrieved evidence is strong enough to support the answer."""

    def verify(self, query: str, evidence: list[dict]) -> dict:
        score = 0.0
        if evidence:
            score = min(1.0, len(evidence) / 5.0)
        return {
            "query": query,
            "has_evidence": bool(evidence),
            "coverage_score": round(score, 2),
            "message": "Evidence coverage is adequate." if evidence else "No evidence was found for this query.",
        }
