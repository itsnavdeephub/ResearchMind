
import requests


class ReaderAgent:
    """Generate a research answer using retrieved evidence."""

    def __init__(self):
        self.api_url = "http://127.0.0.1:8100/v1/chat/completions"
        self.model = "qwen-research"

        # Conservative prompt budget for Qwen's 8192-token context.
        self.max_total_evidence_chars = 5000
        self.max_chunk_chars = 2500
        self.max_output_tokens = 2500

    def read(self, query: str, evidence: list[dict]) -> str:
        if not evidence:
            return f"No evidence was retrieved for the question: {query}."

        evidence_text = []
        total_chars = 0

        for i, item in enumerate(evidence[:5], start=1):
            text = (item.get("text") or "").strip()

            if not text:
                continue

            remaining = self.max_total_evidence_chars - total_chars

            if remaining <= 0:
                break

            excerpt = text[:min(self.max_chunk_chars, remaining)]

            if len(text) > len(excerpt):
                excerpt += "\n[Excerpt truncated]"

            evidence_text.append(f"[Evidence {i}]\n{excerpt}")
            total_chars += len(excerpt)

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
- Clearly distinguish supported conclusions from uncertainty.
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
                "max_tokens": self.max_output_tokens,
            },
            timeout=120,
        )

        if not response.ok:
            print(
                "READER QWEN ERROR:",
                response.status_code,
                response.text[:3000],
                flush=True,
            )

        response.raise_for_status()

        result = response.json()
        content = result["choices"][0]["message"]["content"]

        return (content or "").strip()
