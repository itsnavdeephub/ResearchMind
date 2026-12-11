
import requests


class PlannerAgent:
    """Use the local Qwen model to create a query-specific research plan."""

    def __init__(self):
        self.api_url = "http://127.0.0.1:8100/v1/chat/completions"
        self.model = "qwen-research"

        # Keep the prompt small enough for Qwen's 8192-token context.
        # Reduced from 8000/1600 — planner only needs titles + brief excerpts.
        self.max_total_evidence_chars = 3000
        self.max_chunk_chars = 800
        self._session = requests.Session()

    def plan(self, query: str, evidence: list[dict]) -> list[str]:
        if not evidence:
            return [
                f"Clarify the central question: {query}",
                "Determine whether sufficient evidence is available to answer the question.",
            ]

        evidence_text = []
        total_chars = 0

        for i, item in enumerate(evidence[:5], start=1):
            text = (item.get("text") or "").strip()

            if not text:
                continue

            remaining = self.max_total_evidence_chars - total_chars

            if remaining <= 0:
                break

            # Limit both individual chunks and combined evidence.
            excerpt = text[: min(self.max_chunk_chars, remaining)]

            if len(text) > len(excerpt):
                excerpt += "\n[Excerpt truncated]"

            evidence_text.append(f"[Evidence {i}]\n{excerpt}")
            total_chars += min(len(text), remaining)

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

        # Reserve room for the prompt, response, and safety margin.
        try:
            response = self._session.post(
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
                    "max_tokens": 180,
                },
                timeout=15,
            )

            if response.ok:
                result = response.json()
                content = result["choices"][0]["message"]["content"] or ""
                content = content.strip()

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

                if plan:
                    return plan[:5]

        except Exception as exc:
            pass

        return [
            f"Identify the evidence relevant to: {query}",
            "Compare the retrieved evidence and determine what it supports.",
            "Check whether the evidence is sufficient to answer the question.",
            "Synthesize findings and ground claims with inline citations.",
        ]
