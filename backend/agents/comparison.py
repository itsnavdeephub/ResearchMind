class ComparisonAgent:
    def compare(self, query: str, evidence: list[dict]) -> str:
        return f"Compared {len(evidence)} candidate passages for the query: {query}."
