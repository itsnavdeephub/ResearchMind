import json
import requests


class VerifierAgent:
    """Use the local Qwen model to verify an answer against retrieved evidence."""

    def __init__(self):
        self.api_url = "http://127.0.0.1:8100/v1/chat/completions"
        self.model = "qwen-research"

    def verify(
        self,
        query: str,
        answer: str,
        evidence: list[dict],
    ) -> dict:
        if not evidence:
            return {
                "query": query,
                "verified": False,
                "support_score": 0.0,
                "message": "No evidence was found for this query.",
                "checks": [],
            }

        evidence_text = []

        for i, item in enumerate(evidence[:3], start=1):
            text = (item.get("text") or "").strip()
            if text:
                evidence_text.append(
                    f"[Evidence {i}]\n{text}"
                )

        if not evidence_text:
            return {
                "query": query,
                "verified": False,
                "support_score": 0.0,
                "message": "No usable evidence was found for verification.",
                "checks": [],
            }

        prompt = f"""You are the verification agent for ResearchMind.

Verify whether the generated answer is supported by the retrieved evidence.

User question:
{query}

Generated answer:
{answer}

Retrieved evidence:
{chr(10).join(evidence_text)}

Check:
1. Whether the answer directly addresses the question.
2. Whether its factual claims are supported by the evidence.
3. Whether the answer contains unsupported or invented claims.
4. Whether the evidence is sufficient to justify the answer.

Return ONLY valid JSON in exactly this structure:

{{
  "verified": true,
  "support_score": 0.0,
  "message": "short explanation",
  "checks": [
    {{
      "claim": "claim from the answer",
      "supported": true,
      "reason": "brief reason"
    }}
  ]
}}

Rules:
- support_score must be between 0.0 and 1.0.
- Set verified to true only when the answer is adequately supported.
- Do not add facts that are not present in the evidence.
- If evidence is insufficient, say so.
"""

        response = requests.post(
            self.api_url,
            json={
                "model": self.model,
                "messages": [
                    {
                        "role": "system",
                        "content": "You are a strict research evidence verifier.",
                    },
                    {
                        "role": "user",
                        "content": prompt,
                    },
                ],
                "temperature": 0.1,
                "max_tokens": 700,
            },
            timeout=120,
        )

        response.raise_for_status()

        result = response.json()
        content = result["choices"][0]["message"]["content"].strip()

        # Handle accidental markdown code fences from the model.
        if content.startswith("```"):
            content = content.strip("`")
            if content.startswith("json"):
                content = content[4:].strip()

        verification = json.loads(content)

        return {
            "query": query,
            "verified": bool(verification.get("verified", False)),
            "support_score": float(verification.get("support_score", 0.0)),
            "message": str(verification.get("message", "")),
            "checks": verification.get("checks", []),
        }
