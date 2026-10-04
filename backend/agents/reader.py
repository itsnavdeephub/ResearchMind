import requests


class ReaderAgent:
    """Use the local Qwen model to generate an answer from retrieved evidence."""

    def __init__(self):
        self.api_url = "http://127.0.0.1:8100/v1/chat/completions"
        self.model = "qwen-research"

    def read(self, query: str, evidence: list[dict]) -> str:
        if not evidence:
            return f"No evidence was retrieved for the question: {query}."

        evidence_text = []

        for i, item in enumerate(evidence[:5], start=1):
            payload = item.get("payload", {})
            text = item.get("text", "").strip()
            # text = payload.get("text", "").strip()

            if text:
                evidence_text.append(
                    f"[Evidence {i}]\n{text}"
                )

        if not evidence_text:
            return f"No usable evidence was retrieved for the question: {query}."

        prompt = f"""You are the research answer generator for ResearchMind.

Answer the user's question using ONLY the retrieved evidence below.

User question:
{query}

Retrieved evidence:
{chr(10).join(evidence_text)}

Instructions:
- Give a clear, accurate research answer.
- Do not invent facts that are not supported by the evidence.
- If the evidence is insufficient, explicitly say so.
- Synthesize the evidence rather than simply listing passages.
"""

        response = requests.post(
            self.api_url,
            json={
                "model": self.model,
                "messages": [
                    {
                        "role": "system",
                        "content": "You are a careful research assistant.",
                    },
                    {
                        "role": "user",
                        "content": prompt,
                    },
                ],
                "temperature": 0.2,
                "max_tokens": 700,
            },
            timeout=120,
        )

        response.raise_for_status()

        result = response.json()

        return result["choices"][0]["message"]["content"].strip()
