"""Claim Extractor for ResearchMind Manuscript Studio.

Extracts factual and research-related assertions from manuscript sections and
classifies each claim into rigorous scientific categories:
- established_fact: Established domain knowledge or prior literature assertions (requires citation).
- empirical_claim: Experimental results, metrics, benchmarks, or quantitative findings (requires citation).
- methodological_statement: Architectural or implementation procedures.
- definition: Terminological definitions or theoretical concepts.
- proposed_contribution: The authors' own novel proposals and claimed contributions.
- opinion: Qualitative commentary, speculative discussions, or author perspectives.
"""

from __future__ import annotations

import json
import re
import uuid
from typing import Any
import requests

VALID_CLAIM_TYPES = {
    "established_fact",
    "empirical_claim",
    "methodological_statement",
    "definition",
    "proposed_contribution",
    "opinion",
}


class ClaimExtractor:
    """Extracts and categorizes academic claims from manuscript section text."""

    def __init__(
        self,
        api_url: str = "http://127.0.0.1:8100/v1/chat/completions",
        model: str = "qwen-research",
    ):
        self.api_url = api_url
        self.model = model

    def extract_claims_from_section(
        self,
        section: dict[str, Any],
        manuscript_id: str,
        use_llm: bool = True,
    ) -> list[dict[str, Any]]:
        """Extract structured claims from a manuscript section dictionary."""
        section_id = section.get("section_id") or "section"
        content = section.get("content") or ""
        clean_content = content.strip()

        if not clean_content:
            return []

        claims: list[dict[str, Any]] = []

        if use_llm:
            try:
                claims = self._extract_via_llm(clean_content, manuscript_id, section_id)
            except Exception as exc:
                print(f"[ClaimExtractor] LLM extraction failed ({exc}). Falling back to deterministic rules.")
                claims = []

        if not claims:
            claims = self._extract_via_rules(clean_content, manuscript_id, section_id)

        return claims

    def _extract_via_llm(
        self,
        content: str,
        manuscript_id: str,
        section_id: str,
    ) -> list[dict[str, Any]]:
        """Extract and classify claims using the local vLLM LLM service."""
        prompt = f"""You are an expert scientific peer-review assistant for ResearchMind.
Analyze the following manuscript text and extract factual, research, and empirical claims.
Do NOT extract every single sentence. Ignore structural headings, table markdown, and filler prose.

Classify each meaningful claim strictly into one of:
- "established_fact": Prior research findings or accepted scientific background (requires citation).
- "empirical_claim": Experimental findings, metrics (accuracy, F1, latency), or benchmark comparisons (requires citation).
- "methodological_statement": Description of an algorithmic procedure, architecture, or data processing step.
- "definition": Definition of a concept, term, or mathematical notation.
- "proposed_contribution": Novel claims, stated contributions, or objectives proposed by the manuscript authors.
- "opinion": Author speculation, qualitative interpretation, or subjective perspective.

TEXT TO ANALYZE:
{content[:3500]}

Return ONLY a JSON array of objects with keys:
- "claim_text": The complete, self-contained statement.
- "claim_type": One of ["established_fact", "empirical_claim", "methodological_statement", "definition", "proposed_contribution", "opinion"].
- "requires_citation": Boolean (true if the claim asserts external empirical facts, data metrics, or prior literature).

JSON output:"""

        response = requests.post(
            self.api_url,
            json={
                "model": self.model,
                "messages": [
                    {
                        "role": "system",
                        "content": "You are a scientific claim classification system. Output valid JSON only.",
                    },
                    {"role": "user", "content": prompt},
                ],
                "temperature": 0.1,
                "max_tokens": 1000,
            },
            timeout=5.0,
        )

        if not response.ok:
            return []

        res_json = response.json()
        raw_text = (res_json["choices"][0]["message"].get("content") or "").strip()

        # Clean potential markdown fences
        if raw_text.startswith("```"):
            lines = raw_text.splitlines()
            if lines and lines[0].strip().startswith("```"):
                lines = lines[1:]
            if lines and lines[-1].strip() == "```":
                lines = lines[:-1]
            raw_text = "\n".join(lines).strip()

        parsed = json.loads(raw_text)
        if not isinstance(parsed, list):
            return []

        results = []
        for idx, item in enumerate(parsed, start=1):
            if not isinstance(item, dict):
                continue
            text = (item.get("claim_text") or "").strip()
            if len(text) < 15:
                continue

            c_type = str(item.get("claim_type") or "established_fact").lower().strip()
            if c_type not in VALID_CLAIM_TYPES:
                c_type = "established_fact"

            req_cit = bool(item.get("requires_citation", c_type in {"established_fact", "empirical_claim"}))

            # Extract numeric citations present in text
            cited_indices = [int(m) for m in re.findall(r"\[(\d+)\]", text)]

            results.append({
                "claim_id": f"{section_id}_claim_{idx}_{uuid.uuid4().hex[:6]}",
                "manuscript_id": manuscript_id,
                "section_id": section_id,
                "claim_text": text,
                "requires_citation": req_cit,
                "claim_type": c_type,
                "verification_status": "pending",
                "cited_indices": cited_indices,
            })

        return results

    def _extract_via_rules(
        self,
        content: str,
        manuscript_id: str,
        section_id: str,
    ) -> list[dict[str, Any]]:
        """Deterministic rule-based sentence segmentation and scientific claim classification."""
        # Split sentences while respecting common abbreviations
        clean_text = re.sub(r"<!--.*?-->", "", content)
        clean_text = re.sub(r"^#+.*$", "", clean_text, flags=re.MULTILINE)
        clean_text = re.sub(r"\|.*?\|", "", clean_text)  # Skip markdown table rows

        # Sentence tokenizer
        raw_sentences = re.split(r"(?<=[.!?])\s+(?=[A-Z0-9\[])", clean_text)
        claims: list[dict[str, Any]] = []

        metric_patterns = [
            r"\b\d+(?:\.\d+)?%\b",
            r"\b(?:accuracy|precision|recall|f1|auc|roc|bleu|rouge|rmse|mae)\b",
            r"\bp\s*[<>=]\s*0\.\d+\b",
            r"\bstate-of-the-art\b",
            r"\boutperformed\b",
            r"\bscore of \d+\b",
        ]

        contribution_patterns = [
            r"\bwe propose\b",
            r"\bthis paper presents\b",
            r"\bwe introduce\b",
            r"\bour contribution\b",
            r"\bwe developed\b",
            r"\bwe investigate\b",
            r"\bin this work\b",
        ]

        definition_patterns = [
            r"\bis defined as\b",
            r"\brefers to\b",
            r"\bwe define\b",
            r"\bdenotes\b",
        ]

        opinion_patterns = [
            r"\bwe believe\b",
            r"\bin our view\b",
            r"\barguably\b",
            r"\bit is plausible\b",
            r"\bpromising avenue\b",
        ]

        method_patterns = [
            r"\bwas implemented\b",
            r"\bwe train(?:ed)?\b",
            r"\bparameter(?:s)? were set\b",
            r"\bpreprocessed by\b",
            r"\barchitecture consists of\b",
            r"\blayers?\b",
            r"\bloss function\b",
        ]

        claim_idx = 1
        for s in raw_sentences:
            sentence = s.strip()
            # Clean leading markdown bullets or numbers
            sentence = re.sub(r"^[\*\-\d\.\s]+", "", sentence).strip()

            if len(sentence) < 25:
                continue

            # Don't treat standalone formatting lines or headers as claims
            if sentence.startswith("#") or sentence.startswith("```"):
                continue

            lower_s = sentence.lower()
            cited_indices = [int(m) for m in re.findall(r"\[(\d+)\]", sentence)]

            # 1. Check for author contribution
            if any(re.search(p, lower_s) for p in contribution_patterns):
                c_type = "proposed_contribution"
                req_cit = False

            # 2. Check for empirical claim (metrics, benchmarks)
            elif any(re.search(p, lower_s) for p in metric_patterns):
                c_type = "empirical_claim"
                req_cit = True

            # 3. Check for definition
            elif any(re.search(p, lower_s) for p in definition_patterns):
                c_type = "definition"
                req_cit = False

            # 4. Check for opinion / qualitative reflection
            elif any(re.search(p, lower_s) for p in opinion_patterns):
                c_type = "opinion"
                req_cit = False

            # 5. Check for methodological statement
            elif any(re.search(p, lower_s) for p in method_patterns):
                c_type = "methodological_statement"
                # If citing external method, may require citation
                req_cit = bool(cited_indices)

            # 6. Prior literature / established fact
            elif cited_indices or any(w in lower_s for w in ["demonstrated", "shown", "literature", "studies", "previous work", "reported", "widely used"]):
                c_type = "established_fact"
                req_cit = True
            else:
                # General descriptive fact or statement
                c_type = "established_fact" if len(sentence) > 40 else "methodological_statement"
                req_cit = bool(cited_indices)

            claims.append({
                "claim_id": f"{section_id}_claim_{claim_idx}_{uuid.uuid4().hex[:6]}",
                "manuscript_id": manuscript_id,
                "section_id": section_id,
                "claim_text": sentence,
                "requires_citation": req_cit,
                "claim_type": c_type,
                "verification_status": "pending",
                "cited_indices": cited_indices,
            })
            claim_idx += 1

        return claims
