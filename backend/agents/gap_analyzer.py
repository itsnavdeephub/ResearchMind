import json
import re
from typing import Any

import requests
import os

class GapAnalyzer:
    """
    Identify potential research gaps from retrieved ResearchMind evidence.

    Uses the existing local OpenAI-compatible Qwen endpoint.
    Returns a list of human-readable potential gaps.
    """

    def __init__(
            self,
            api_url: str | None = None,
            model: str = "qwen-research",
            timeout: int = 120,
            max_evidence: int = 8,
            max_chars_per_passage: int = 2500,
    ):
        self.api_url = (
                api_url
                or os.getenv("RESEARCHMIND_LLM_API_URL")
                or "http://127.0.0.1:8100/v1/chat/completions"
        )
        self.model = model
        self.timeout = timeout
        self.max_evidence = max_evidence
        self.max_chars_per_passage = max_chars_per_passage

    @staticmethod
    def _get_value(item: dict[str, Any], key: str) -> Any:
        """Read a field from the result or its nested payload."""
        value = item.get(key)

        if value is None or value == "":
            payload = item.get("payload", {})
            if isinstance(payload, dict):
                value = payload.get(key)

        return value

    def _prepare_evidence(self, evidence: list[dict[str, Any]]) -> list[str]:
        """Convert retrieved passages into clearly identified evidence."""
        prepared = []

        for index, item in enumerate(evidence[: self.max_evidence], start=1):
            if not isinstance(item, dict):
                continue

            text = self._get_value(item, "text")
            if not isinstance(text, str) or not text.strip():
                continue

            document_id = self._get_value(item, "document_id") or "unknown-document"
            chunk_id = self._get_value(item, "chunk_id") or (
                f"{document_id}_chunk_{self._get_value(item, 'chunk_number')}"
            )
            title = self._get_value(item, "title") or "Unknown title"
            year = self._get_value(item, "year")
            doi = self._get_value(item, "doi")

            metadata = [
                f"Evidence ID: {chunk_id}",
                f"Document ID: {document_id}",
                f"Title: {title}",
            ]

            if year:
                metadata.append(f"Year: {year}")

            if doi:
                metadata.append(f"DOI: {doi}")

            passage = text.strip()[: self.max_chars_per_passage]

            prepared.append(
                f"[Evidence {index}]\n"
                + "\n".join(metadata)
                + f"\nPassage:\n{passage}"
            )

        return prepared

    @staticmethod
    def _parse_response(content: str) -> Any:
        """Parse JSON returned by the model, including fenced JSON."""
        cleaned = content.strip()

        # Remove optional Markdown code fences.
        cleaned = re.sub(
            r"^\s*```(?:json)?\s*",
            "",
            cleaned,
            flags=re.IGNORECASE,
        )
        cleaned = re.sub(r"\s*```\s*$", "", cleaned)

        try:
            return json.loads(cleaned)
        except json.JSONDecodeError:
            # Some models add a short explanation around the JSON.
            start = cleaned.find("{")
            end = cleaned.rfind("}")

            if start != -1 and end > start:
                return json.loads(cleaned[start : end + 1])

            raise ValueError(
                "The model did not return valid JSON for gap analysis."
            )

    @staticmethod
    def _normalize_gaps(parsed: Any) -> list[str]:
        """Convert the model's JSON response to list[str]."""
        if isinstance(parsed, list):
            gaps = parsed
        elif isinstance(parsed, dict):
            gaps = parsed.get("gaps", parsed.get("potential_gaps", []))
        else:
            raise ValueError(
                "Unexpected gap-analysis response format."
            )

        if not isinstance(gaps, list):
            raise ValueError(
                "The 'gaps' field in the model response must be a list."
            )

        normalized = []

        for gap in gaps:
            if isinstance(gap, str):
                text = gap.strip()
                if text:
                    normalized.append(text)

            elif isinstance(gap, dict):
                description = (
                    gap.get("gap")
                    or gap.get("description")
                    or gap.get("potential_gap")
                )

                if not isinstance(description, str) or not description.strip():
                    continue

                parts = [description.strip()]

                evidence_ids = gap.get("evidence_ids", [])
                if isinstance(evidence_ids, list) and evidence_ids:
                    ids = ", ".join(str(value) for value in evidence_ids)
                    parts.append(f"Supporting evidence IDs: {ids}")

                reasoning = gap.get("reasoning") or gap.get("reason")
                if isinstance(reasoning, str) and reasoning.strip():
                    parts.append(f"Rationale: {reasoning.strip()}")

                confidence = gap.get("confidence")
                if isinstance(confidence, str) and confidence.strip():
                    parts.append(f"Confidence: {confidence.strip()}")

                follow_up = gap.get("follow_up")
                if isinstance(follow_up, str) and follow_up.strip():
                    parts.append(f"Suggested follow-up: {follow_up.strip()}")

                normalized.append(" ".join(parts))

        if not normalized:
            return [
                "No specific potential research gaps could be established "
                "from the supplied evidence. This does not prove that no "
                "research gaps exist."
            ]

        return normalized

    def detect_gaps(
        self,
        query: str,
        evidence: list[dict[str, Any]],
    ) -> list[str]:
        """
        Identify potential research gaps supported by retrieved passages.

        Args:
            query: The research question or topic.
            evidence: Retrieved evidence dictionaries from ResearchMind.

        Returns:
            A list of potential research gaps with supporting evidence IDs.
        """
        if not isinstance(query, str) or not query.strip():
            raise ValueError("The research query must be a non-empty string.")

        if not evidence:
            return [
                "No evidence is available for gap analysis. "
                "Retrieve relevant research papers first."
            ]

        prepared_evidence = self._prepare_evidence(evidence)

        if not prepared_evidence:
            return [
                "No usable text passages were found in the supplied evidence. "
                "Check that retrieved results contain a non-empty 'text' field."
            ]

        evidence_text = "\n\n".join(prepared_evidence)

        prompt = f"""
You are the research-gap analysis component of ResearchMind.

Research question:
{query}

Retrieved research evidence:
{evidence_text}

Task:
Identify potential research gaps that can reasonably be inferred from
the supplied passages.

Rules:
1. Use only the supplied evidence.
2. Distinguish an explicitly stated limitation from a gap you infer.
3. Do not claim that a topic has never been studied merely because it is
   absent from these passages.
4. Treat missing information as a possible evidence or coverage gap,
   not proof of a gap in the entire research field.
5. Do not invent studies, results, authors, citations, or limitations.
6. Link each proposed gap to the relevant Evidence ID when possible.
7. If the evidence is insufficient, return no speculative gaps and explain
   the insufficiency in the JSON response.
8. Prefer specific gaps concerning methods, datasets, evaluation,
   generalization, reproducibility, comparison, or unanswered questions
   only when the passages support those observations.
9. Return at most five concise findings.
10. Return valid JSON only, using this schema:

{{
  "gaps": [
    {{
      "gap": "Specific potential research gap",
      "evidence_ids": ["document_chunk_id"],
      "reasoning": "What the passages support and what remains uncertain",
      "confidence": "low",
      "follow_up": "A concrete way to investigate the possible gap"
    }}
  ]
}}
"""

        try:
            response = requests.post(
                self.api_url,
                json={
                    "model": self.model,
                    "messages": [
                        {
                            "role": "system",
                            "content": (
                                "You are a careful research analyst. "
                                "Never fabricate evidence. Return valid JSON."
                            ),
                        },
                        {
                            "role": "user",
                            "content": prompt,
                        },
                    ],
                    "temperature": 0.1,
                    "max_tokens": 1000,
                },
                timeout=self.timeout,
            )
            response.raise_for_status()

            result = response.json()
            content = result["choices"][0]["message"]["content"]

            if not isinstance(content, str) or not content.strip():
                raise ValueError("The model returned an empty response.")

            parsed = self._parse_response(content)
            return self._normalize_gaps(parsed)

        except requests.RequestException as exc:
            raise RuntimeError(
                "Gap analysis could not contact the local Qwen API. "
                "Check that the model server is running at "
                f"{self.api_url}. Details: {exc}"
            ) from exc

        except (KeyError, IndexError, TypeError) as exc:
            raise RuntimeError(
                "The local model returned an unexpected API response."
            ) from exc

        except ValueError as exc:
            raise RuntimeError(
                f"Gap analysis returned an invalid result: {exc}"
            ) from exc