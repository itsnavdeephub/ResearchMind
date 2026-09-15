class GapAnalyzer:
    def detect_gaps(self, query: str, evidence: list[dict]) -> list[str]:
        if not evidence:
            return ["No evidence available for gap analysis."]
        return ["Need broader retrieval if the query requires cross-paper comparison."]
