class CriticAgent:
    def critique(self, query: str, evidence: list[dict]) -> str:
        if not evidence:
            return "No evidence to critique."
        return "The strongest retrieved evidence is consistent and relevant to the query."
