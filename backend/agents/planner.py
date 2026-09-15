class PlannerAgent:
    """Turn the user question into a research plan based on retrieved evidence."""

    def plan(self, query: str, evidence: list[dict]) -> list[str]:
        plan = [
            f"Clarify the central question: {query}",
            "Gather the strongest evidence chunks from the indexed corpus.",
            "Compare supporting and contradictory viewpoints in the evidence set.",
            "Validate the answer against the most relevant retrieved passages.",
        ]
        if evidence:
            plan.append(
                f"Prioritize evidence from the top-ranked result: {evidence[0].get('payload', {}).get('text', '')[:140]}"
            )
        return plan
