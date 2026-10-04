import requests


class PlannerAgent:
    """Use the local Qwen model to create a query-specific research plan."""

    def __init__(self):
        self.api_url = "http://127.0.0.1:8100/v1/chat/completions"
        self.model = "qwen-research"

    def plan(self, query: str, evidence: list[dict]) -> list[str]:
        if not evidence:
            return [
                f"Clarify the central question: {query}",
                "Determine whether sufficient evidence is available to answer the question.",
            ]

        evidence_text = []

        for i, item in enumerate(evidence[:5], start=1):
            text = (item.get("text") or "").strip()
            if text:
                evidence_text.append(
                    f"[Evidence {i}]\n{text}"
                )

        if not evidence_text:
            return [
                f"Clarify the central question: {query}",
                "No usable evidence was retrieved.",
            ]

        prompt = f"""You are the research planning agent for ResearchMind.

Create a concise research plan for answering the user's question using ONLY
the retrieved evidence below.

User question:
{query}

Retrieved evidence:
{chr(10).join(evidence_text)}

Instructions:
- Create 3 to 5 concrete steps.
- Make the steps specific to the user's question.
- Focus on what must be established from the evidence.
- Do not invent facts.
- Do not answer the question.
- Return ONLY the numbered plan, one step per line.
"""

        response = requests.post(
            self.api_url,
            json={
                "model": self.model,
                "messages": [
                    {
                        "role": "system",
                        "content": "You are a careful research planning assistant.",
                    },
                    {
                        "role": "user",
                        "content": prompt,
                    },
                ],
                "temperature": 0.2,
                "max_tokens": 300,
            },
            timeout=120,
        )

        response.raise_for_status()

        result = response.json()
        content = result["choices"][0]["message"]["content"].strip()

        plan = []

        for line in content.splitlines():
            line = line.strip()
            if not line:
                continue

            # Remove common numbering such as "1.", "2)", or "-".
            cleaned = line.lstrip("-• ").strip()

            if len(cleaned) > 2 and cleaned[0].isdigit():
                cleaned = cleaned.lstrip("0123456789").lstrip(".-) ").strip()

            if cleaned:
                plan.append(cleaned)

        return plan[:5]