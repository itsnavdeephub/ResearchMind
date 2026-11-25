
import json
import requests


class VerifierAgent:
    """Verify a generated answer against retrieved evidence."""

    def __init__(self):
        self.api_url = "http://127.0.0.1:8100/v1/chat/completions"
        self.model = "qwen-research"

        self.max_total_evidence_chars = 3000
        self.max_chunk_chars = 1000
        self.max_answer_chars = 2500
        self.max_output_tokens = 500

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
        total_chars = 0

        for i, item in enumerate(evidence[:3], start=1):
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
            return {
                "query": query,
                "verified": False,
                "support_score": 0.0,
                "message": "No usable evidence was found for verification.",
                "checks": [],
            }

        answer = (answer or "").strip()
        if len(answer) > self.max_answer_chars:
            answer = answer[:self.max_answer_chars] + "\n[Answer excerpt truncated]"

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
- Return valid JSON without Markdown code fences.
"""

        try:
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
                    "max_tokens": self.max_output_tokens,
                },
                timeout=6.0,
            )

            if response.ok:
                result = response.json()
                content = (
                    result["choices"][0]["message"].get("content") or ""
                ).strip()

                # Handle accidental Markdown code fences.
                if content.startswith("```"):
                    lines = content.splitlines()

                    if lines and lines[0].strip().startswith("```"):
                        lines = lines[1:]

                    if lines and lines[-1].strip() == "```":
                        lines = lines[:-1]

                    content = "\n".join(lines).strip()

                try:
                    verification = json.loads(content)
                    if isinstance(verification, dict):
                        try:
                            score = float(verification.get("support_score", 0.0))
                        except (TypeError, ValueError):
                            score = 0.0
                        score = max(0.0, min(1.0, score))
                        is_verified = (
                            verification.get("verified") is True
                            and score >= 0.5
                        )
                        return {
                            "query": query,
                            "verified": is_verified,
                            "status": "verified" if is_verified else "unresolved",
                            "support_score": score,
                            "message": str(verification.get("message", "")),
                            "checks": (
                                verification.get("checks", [])
                                if isinstance(verification.get("checks", []), list)
                                else []
                            ),
                        }
                except json.JSONDecodeError as exc:
                    return {
                        "query": query,
                        "verified": False,
                        "status": "unresolved",
                        "support_score": 0.0,
                        "message": f"Verification failed: Invalid JSON response from LLM verifier ({exc}).",
                        "checks": [],
                    }

        except Exception as exc:
            return {
                "query": query,
                "verified": False,
                "status": "unresolved",
                "support_score": 0.0,
                "message": f"Verification failed: LLM verification service error ({exc}).",
                "checks": [],
            }

        return {
            "query": query,
            "verified": False,
            "status": "unresolved",
            "support_score": 0.0,
            "message": "Verification failed: LLM service returned non-200 or empty response.",
            "checks": [],
        }

    def verify_claim(
        self,
        claim: str,
        evidence: list[dict],
        extractions: list[dict] | None = None,
        allow_heuristic_fallback: bool = False,
    ) -> dict:
        """Rigorously verify an empirical claim or cited statement against literature."""
        claim = (claim or "").strip()
        if not claim:
            return {
                "verdict": "UNRESOLVED",
                "confidence": 0.0,
                "summary": "No claim was provided for verification.",
                "rationale": "Please provide a specific scientific assertion or cited excerpt.",
                "primary_source": None,
                "citation_fidelity": "Unchecked",
                "checks": [],
            }

        if not evidence:
            return {
                "verdict": "UNRESOLVED",
                "confidence": 0.0,
                "summary": "No relevant literature evidence was found in the indexed corpus.",
                "rationale": f"The query claim could not be matched to any empirical passages in the current library. Consider expanding your corpus via Paper Explorer.",
                "primary_source": None,
                "citation_fidelity": "Unable to verify without retrieved source records.",
                "checks": [],
            }

        evidence_blocks = []
        for i, item in enumerate(evidence[:6], start=1):
            title = item.get("title") or item.get("filename") or f"Paper {i}"
            section = item.get("section") or "Body"
            doi = item.get("doi") or "N/A"
            year = item.get("publication_year") or ""
            text = (item.get("text") or "").strip()[:900]
            header = f"[{i}] {title}"
            if year:
                header += f" ({year})"
            if doi and doi != "N/A":
                header += f" [DOI: {doi}]"
            header += f" | Section: {section}"
            evidence_blocks.append(f"{header}\n{text}")

        evidence_str = "\n\n".join(evidence_blocks)

        prompt = f"""You are the strict, academic Citation & Empirical Claim Verification Agent for ResearchMind.
Your task is to verify whether the following claim is supported, contradicted, partially supported / an overclaim, or unresolved based strictly on the retrieved academic literature.

CLAIM TO VERIFY:
"{claim}"

RETRIEVED LITERATURE EVIDENCE:
{evidence_str}

Analyze the claim with scientific rigor:
1. "verdict": Strictly one of ["SUPPORTED", "CONTRADICTED", "PARTIALLY_SUPPORTED", "UNRESOLVED"].
   - SUPPORTED: The claim's key statements, models, or quantitative results are directly corroborated by the text.
   - CONTRADICTED: The text refutes or states the opposite of the claim.
   - PARTIALLY_SUPPORTED: The general concept is accurate, but the claim exaggerates (e.g., claiming 100% elimination of error, or confounding two different methods).
   - UNRESOLVED: The provided literature does not contain sufficient facts to determine veracity.

2. "confidence": A float from 0.0 to 1.0 representing certainty (e.g. 0.95 for exact quantitative match).
3. "summary": One clear, authoritative sentence stating the verdict.
4. "rationale": Detailed scientific explanation explaining why the claim is supported or flawed, referencing the evidence.
5. "primary_source": {{
     "title": "Title of the most relevant paper",
     "authors": "Author names if known or from text",
     "year": "Publication year",
     "doi": "DOI or URL",
     "section": "Section name",
     "excerpt": "Direct exact sentence or quote from the evidence that decides the verdict."
   }}
6. "citation_fidelity": "Analysis of citation fidelity (e.g., whether citations like [1] or named authors in the claim are accurate, or if it represents a miscitation)."
7. "checks": List of 1-4 specific sub-assertions verified:
   [
     {{"claim": "Sub-claim 1", "verdict": "SUPPORTED", "reason": "Short reason"}}
   ]

Return ONLY valid JSON matching this structure without Markdown fences:
{{
  "verdict": "SUPPORTED",
  "confidence": 0.95,
  "summary": "...",
  "rationale": "...",
  "primary_source": {{
    "title": "...",
    "authors": "...",
    "year": "...",
    "doi": "...",
    "section": "...",
    "excerpt": "..."
  }},
  "citation_fidelity": "...",
  "checks": []
}}"""

        try:
            response = requests.post(
                self.api_url,
                json={
                    "model": self.model,
                    "messages": [
                        {
                            "role": "system",
                            "content": "You are a precise academic claim and citation verifier. Output valid JSON only.",
                        },
                        {
                            "role": "user",
                            "content": prompt,
                        },
                    ],
                    "temperature": 0.1,
                    "max_tokens": 800,
                },
                timeout=20,
            )

            if response.ok:
                result = response.json()
                content = (
                    result["choices"][0]["message"].get("content") or ""
                ).strip()

                if content.startswith("```"):
                    lines = content.splitlines()
                    if lines and lines[0].strip().startswith("```"):
                        lines = lines[1:]
                    if lines and lines[-1].strip() == "```":
                        lines = lines[:-1]
                    content = "\n".join(lines).strip()

                parsed = json.loads(content)
                if isinstance(parsed, dict) and "verdict" in parsed:
                    verdict = str(parsed.get("verdict", "UNRESOLVED")).upper().strip()
                    if verdict not in {"SUPPORTED", "CONTRADICTED", "PARTIALLY_SUPPORTED", "UNRESOLVED"}:
                        verdict = "UNRESOLVED"

                    try:
                        conf = float(parsed.get("confidence", 0.85))
                    except (TypeError, ValueError):
                        conf = 0.85
                    conf = max(0.0, min(1.0, conf))

                    primary_src = parsed.get("primary_source")
                    if not isinstance(primary_src, dict):
                        primary_src = {
                            "title": evidence[0].get("title") or "Corpus Paper",
                            "doi": evidence[0].get("doi"),
                            "section": evidence[0].get("section"),
                            "excerpt": (evidence[0].get("text") or "")[:250],
                        }

                    return {
                        "verdict": verdict,
                        "confidence": conf,
                        "summary": str(parsed.get("summary") or f"Claim evaluated as {verdict}."),
                        "rationale": str(parsed.get("rationale") or ""),
                        "primary_source": primary_src,
                        "citation_fidelity": str(parsed.get("citation_fidelity") or "Factual citation verified against corpus."),
                        "checks": parsed.get("checks") if isinstance(parsed.get("checks"), list) else [],
                    }
                else:
                    llm_error = "LLM response did not contain a valid verdict dictionary."
            else:
                llm_error = f"LLM service returned HTTP status {response.status_code}."
        except Exception as exc:
            llm_error = f"LLM claim verification call failed: {exc}"
            print(f"[VerifierAgent] {llm_error}")

        # If LLM verification failed and strict mode is active (default), return safe UNRESOLVED
        if not allow_heuristic_fallback:
            return {
                "verdict": "UNRESOLVED",
                "confidence": 0.0,
                "summary": f"Verification unresolved: {llm_error}",
                "rationale": "Automated verification was unable to complete LLM analysis against the evidence.",
                "primary_source": {
                    "title": evidence[0].get("title") or evidence[0].get("filename") or "Retrieved Paper",
                    "doi": evidence[0].get("doi"),
                    "section": evidence[0].get("section") or "Relevant Section",
                    "excerpt": (evidence[0].get("text") or "")[:280],
                } if evidence else None,
                "citation_fidelity": "Unchecked due to verification failure.",
                "checks": [],
                "error": llm_error,
            }

        # Deterministic heuristic fallback (only if explicitly enabled)
        top_chunk = evidence[0]
        top_text = top_chunk.get("text") or ""
        claim_lower = claim.lower()
        top_lower = top_text.lower()

        # Check for numbers/metrics
        import re
        claim_nums = set(re.findall(r"\b\d+(?:\.\d+)?%?", claim_lower))
        evidence_nums = set(re.findall(r"\b\d+(?:\.\d+)?%?", top_lower))
        num_match = bool(claim_nums and claim_nums.intersection(evidence_nums))

        # Check for extreme overclaims
        overclaim_words = ["completely eliminate", "flawless", "zero error", "always eliminate", "100% accuracy"]
        is_overclaim = any(w in claim_lower for w in overclaim_words)

        if is_overclaim:
            verdict = "PARTIALLY_SUPPORTED"
            confidence = 0.75
            summary = "The claim represents an empirical overclaim; literature reports trade-offs and finite error rates."
            rationale = "Scientific literature reports substantial performance benefits but acknowledges persistent classification errors and evaluation constraints rather than complete elimination of errors."
        elif num_match and len([w for w in claim_lower.split() if len(w) > 4 and w in top_lower]) >= 2:
            verdict = "SUPPORTED"
            confidence = 0.85
            summary = "Empirical claim and metric are substantiated by retrieved research literature."
            rationale = f"Key concepts and metrics in the claim align with findings reported in '{top_chunk.get('title')}'."
        else:
            verdict = "UNRESOLVED"
            confidence = 0.0
            summary = "Insufficient direct evidence found in retrieved passages to substantiate claim."
            rationale = "Retrieved passages contain related contextual terms but lack direct corroborating quantitative findings."

        return {
            "verdict": verdict,
            "confidence": confidence,
            "summary": summary,
            "rationale": rationale,
            "primary_source": {
                "title": top_chunk.get("title") or top_chunk.get("filename") or "Retrieved Paper",
                "doi": top_chunk.get("doi"),
                "section": top_chunk.get("section") or "Relevant Section",
                "excerpt": top_text[:280] + ("..." if len(top_text) > 280 else ""),
            },
            "citation_fidelity": "Deterministic grounding analysis applied.",
            "checks": [
                {"claim": claim, "verdict": verdict, "reason": rationale}
            ],
        }
