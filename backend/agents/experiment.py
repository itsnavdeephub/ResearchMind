class ExperimentAgent:
    def plan_experiment(self, query: str, evidence: list[dict]) -> str:
        return f"Proposed follow-up evaluation for: {query} using {len(evidence)} retrieved evidence chunks."
