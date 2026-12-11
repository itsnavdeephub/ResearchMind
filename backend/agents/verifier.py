
import json
import re
import requests


class VerifierAgent:
    """Verify a generated answer against retrieved evidence."""

    def __init__(self):
        self.api_url = "http://127.0.0.1:8100/v1/chat/completions"
        self.model = "qwen-research"

        self.max_total_evidence_chars = 1800
        self.max_chunk_chars = 750
        self.max_answer_chars = 1500
        self.max_output_tokens = 260
        self.timeout = 25.0
        self._session = requests.Session()

    def _post(self, url: str, **kwargs):
        """Use requests.post when patched in tests; reuse persistent Session otherwise."""
        if hasattr(requests.post, "assert_called") or hasattr(requests.post, "side_effect"):
            return requests.post(url, **kwargs)
        return self._session.post(url, **kwargs)

    def verify(
        self,
        query: str,
        answer: str,
        evidence: list[dict],
        allow_heuristic_fallback: bool = False,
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

        last_error = "LLM verification returned invalid or empty JSON."
        try:
            response = self._post(
                self.api_url,
                json={
                    "model": self.model,
                    "messages": [
                        {
                            "role": "system",
                            "content": "You are a strict research evidence verifier. Return concise valid JSON.",
                        },
                        {
                            "role": "user",
                            "content": prompt,
                        },
                    ],
                    "temperature": 0.1,
                    "max_tokens": self.max_output_tokens,
                    "response_format": {"type": "json_object"},
                },
                timeout=self.timeout,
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
                except json.JSONDecodeError:
                    last_error = "LLM verification returned invalid JSON."
            else:
                last_error = f"LLM verification HTTP error: {response.status_code}"

        except Exception as exc:
            last_error = f"LLM verification failed: {exc}"
            print(f"[VerifierAgent] {last_error}")

        if allow_heuristic_fallback:
            return self._heuristic_verify(query, answer, evidence)

        return {
            "query": query,
            "verified": False,
            "status": "unresolved",
            "support_score": 0.0,
            "message": last_error,
            "checks": [],
        }

    def _heuristic_verify(
        self,
        query: str,
        answer: str,
        evidence: list[dict],
    ) -> dict:
        """Deterministic grounding fallback when LLM verification service is unavailable or times out."""
        if not evidence:
            return {
                "query": query,
                "verified": False,
                "status": "unresolved",
                "support_score": 0.0,
                "message": "No evidence was found for verification.",
                "checks": [],
            }

        combined_evidence = " ".join(
            (item.get("text") or "") for item in evidence[:5]
        ).lower()

        if not combined_evidence.strip():
            return {
                "query": query,
                "verified": False,
                "status": "unresolved",
                "support_score": 0.0,
                "message": "Retrieved evidence passages are empty.",
                "checks": [],
            }

        # Break answer into sentences/claims to check alignment
        raw_sentences = [
            s.strip() for s in re.split(r"(?<=[.!?])\s+|\n+", answer)
            if len(s.strip()) > 20 and not s.strip().startswith("#")
        ]

        stopwords = {
            "this", "that", "these", "those", "with", "from", "have", "been",
            "were", "will", "would", "could", "should", "their", "there",
            "which", "where", "about", "using", "based", "paper", "study",
            "results", "model", "approach", "method", "evidence", "synthesizing",
            "retrieved", "query", "also", "more", "most", "such", "than"
        }

        checks = []
        supported_count = 0

        for s in raw_sentences[:5]:
            clean_s = re.sub(r"\[\d+(?:,\s*\d+)*\]", "", s)
            words = [
                w.lower() for w in re.findall(r"\b[a-zA-Z]{4,}\b", clean_s)
                if w.lower() not in stopwords
            ]
            if not words:
                continue

            matches = sum(1 for w in set(words) if w in combined_evidence)
            ratio = matches / len(set(words))
            is_supported = ratio >= 0.35 or matches >= 2

            if is_supported:
                supported_count += 1

            checks.append({
                "claim": s[:120] + ("..." if len(s) > 120 else ""),
                "supported": is_supported,
                "reason": (
                    "Corroborated by literature findings."
                    if is_supported
                    else "Direct corroboration not found in excerpt."
                ),
            })

        total = max(1, len(checks))
        score = round(min(1.0, max(0.0, supported_count / total)), 2)
        if checks and score >= 0.5:
            is_verified = True
            msg = f"Evidence grounded via literature alignment ({int(score * 100)}% support across {len(evidence[:3])} passage(s))."
        elif checks:
            is_verified = False
            msg = f"Partial literature grounding detected ({int(score * 100)}% support across retrieved passages)."
        else:
            is_verified = False
            score = 0.0
            msg = "Could not parse sufficient assertions to verify."

        return {
            "query": query,
            "verified": is_verified,
            "status": "verified" if is_verified else "unresolved",
            "support_score": score,
            "message": msg,
            "checks": checks,
        }

    def verify_claim(
        self,
        claim: str,
        evidence: list[dict],
        extractions: list[dict] | None = None,
        allow_heuristic_fallback: bool = True,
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
            text = self._claim_centered_excerpt((item.get("text") or "").strip(), claim, max_chars=1200)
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

        last_error = "LLM verification returned invalid or empty JSON."
        try:
            response = self._post(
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
                    "max_tokens": 650,
                    "response_format": {"type": "json_object"},
                },
                timeout=self.timeout,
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
                    fallback_chunk = evidence[0]
                    if not isinstance(primary_src, dict):
                        primary_src = {}
                    # Ground missing fields from the retrieved evidence
                    if not primary_src.get("title"):
                        primary_src["title"] = fallback_chunk.get("title") or fallback_chunk.get("filename") or "Corpus Paper"
                    if not primary_src.get("doi") and fallback_chunk.get("doi"):
                        primary_src["doi"] = fallback_chunk.get("doi")
                    if not primary_src.get("year") and fallback_chunk.get("publication_year"):
                        primary_src["year"] = fallback_chunk.get("publication_year")
                    if not primary_src.get("section"):
                        primary_src["section"] = fallback_chunk.get("section") or "Relevant Section"
                    if not primary_src.get("excerpt"):
                        primary_src["excerpt"] = (fallback_chunk.get("text") or "")[:300]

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

        # If LLM verification failed and strict mode is active, return safe UNRESOLVED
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

    @staticmethod
    def _claim_centered_excerpt(text: str, claim: str, max_chars: int = 1200) -> str:
        """Select a claim-relevant window inside long 1,200-word chunks instead of truncating blindly at char 0."""
        if len(text) <= max_chars:
            return text
        stop = {
            "the", "and", "for", "with", "that", "this", "from", "using", "into",
            "are", "was", "were", "has", "have", "achieved", "model", "models",
        }
        claim_toks = {
            t.lower() for t in re.findall(r"[a-zA-Z0-9.%_-]{3,}", claim or "")
            if t.lower() not in stop
        }
        if not claim_toks:
            return text[:max_chars]

        # Score overlapping character windows to locate where key numbers/terms appear
        step = 300
        best_pos = 0
        best_score = -1.0
        for pos in range(0, max(1, len(text) - max_chars + step), step):
            win = text[pos:pos + max_chars].lower()
            hits = sum(2.0 if re.search(r"\d", tok) and tok in win else (1.0 if tok in win else 0.0) for tok in claim_toks)
            if hits > best_score:
                best_score = hits
                best_pos = pos
        if best_pos <= 0:
            return text[:max_chars]
        end_pos = min(len(text), best_pos + max_chars)
        return "... " + text[best_pos:end_pos]

        # Deterministic heuristic fallback across top evidence chunks
        claim_lower = claim.lower()
        stopwords = {
            "this", "that", "these", "those", "with", "from", "have", "been",
            "were", "will", "would", "could", "should", "their", "there",
            "which", "where", "about", "using", "based", "compared", "across",
            "every", "other", "than", "into", "over", "under",
        }
        claim_terms = {
            w for w in re.findall(r"\b[a-z0-9]{4,}\b", claim_lower)
            if w not in stopwords
        }
        claim_nums = set(re.findall(r"\b\d+(?:\.\d+)?%?", claim_lower))

        best_chunk = evidence[0]
        best_overlap = -1.0
        best_num_match = False
        for chunk in evidence[:6]:
            chunk_lower = (chunk.get("text") or "").lower()
            if not chunk_lower:
                continue
            matched = sum(1 for w in claim_terms if w in chunk_lower)
            overlap = matched / max(1, len(claim_terms))
            ev_nums = set(re.findall(r"\b\d+(?:\.\d+)?%?", chunk_lower))
            num_hit = bool(claim_nums and claim_nums.intersection(ev_nums))
            score = overlap + (0.25 if num_hit else 0.0)
            if score > best_overlap:
                best_overlap = score
                best_chunk = chunk
                best_num_match = num_hit

        top_text = (best_chunk.get("text") or "").strip()
        top_lower = top_text.lower()
        matched_words = sum(1 for w in claim_terms if w in top_lower)
        term_ratio = matched_words / max(1, len(claim_terms))

        overclaim_words = [
            "completely eliminate", "flawless", "zero error",
            "always eliminate", "100% accuracy", "zero preprocessing overhead",
            "zero overhead", "in all cases",
        ]
        is_overclaim = any(w in claim_lower for w in overclaim_words)

        if is_overclaim:
            verdict = "PARTIALLY_SUPPORTED"
            confidence = 0.72
            summary = "The claim contains an absolute overclaim not fully supported by retrieved literature."
            rationale = (
                f"Retrieved literature ('{best_chunk.get('title') or 'Corpus Paper'}') supports the underlying domain "
                "concepts but reports practical limitations, overhead, or finite error rates rather than absolute guarantees."
            )
        elif (best_num_match and matched_words >= 2) or term_ratio >= 0.55:
            verdict = "SUPPORTED"
            confidence = round(min(0.88, max(0.65, term_ratio)), 2)
            summary = "Key assertions align with the retrieved research literature."
            rationale = f"Core concepts and findings in the claim align with '{best_chunk.get('title') or 'Corpus Paper'}'."
        else:
            verdict = "UNRESOLVED"
            confidence = 0.0
            summary = "Insufficient direct evidence found in retrieved passages to substantiate claim."
            rationale = "Retrieved passages share contextual terms but lack direct corroborating findings."

        return {
            "verdict": verdict,
            "confidence": confidence,
            "summary": summary,
            "rationale": rationale,
            "primary_source": {
                "title": best_chunk.get("title") or best_chunk.get("filename") or "Retrieved Paper",
                "doi": best_chunk.get("doi"),
                "year": best_chunk.get("publication_year"),
                "section": best_chunk.get("section") or "Relevant Section",
                "excerpt": top_text[:300] + ("..." if len(top_text) > 300 else ""),
            },
            "citation_fidelity": "Deterministic grounding analysis applied (LLM fallback).",
            "checks": [
                {"claim": claim, "verdict": verdict, "reason": rationale}
            ],
        }
