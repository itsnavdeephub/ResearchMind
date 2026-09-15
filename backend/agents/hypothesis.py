class HypothesisAgent:
    def formulate(self, query: str, evidence: list[dict]) -> str:
        if not evidence:
            return f"No hypothesis generated for: {query}."
        return f"Hypothesis: the top-ranked evidence indicates the query is best answered by synthesizing the strongest matches."
