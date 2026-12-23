"""Conversation-aware chat and research routing for ResearchMind.

Uses the project's existing local OpenAI-compatible Qwen server.
Does not instantiate another embedding model.
"""

from __future__ import annotations

import json
import re
from typing import Any

import requests


class AssistantService:
    def __init__(
        self,
        research_pipeline: Any,
        api_url: str = "http://127.0.0.1:8100/v1/chat/completions",
        model: str = "qwen-research",
        timeout: int = 120,
        max_history_messages: int = 8,  # reduced from 12 — fewer tokens sent per turn
    ) -> None:
        self.research_pipeline = research_pipeline
        self.api_url = api_url
        self.model = model
        self.timeout = timeout
        self.max_history_messages = max_history_messages
        self._session = requests.Session()

    # ---------------------------------------------------------
    # Fast regex-first intent classifier (no LLM round-trip)
    # ---------------------------------------------------------

    # Patterns that confidently signal "research" without needing the LLM
    _RESEARCH_RE = re.compile(
        r"\b(research|papers?|literature review|citations?|compare|comparison|"
        r"research gap|hypothes[ie]s|experiment plan|methodology|state of the art|"
        r"retrieve evidence|according to (?:the )?papers?|scientific evidence|"
        r"related work|survey|benchmark|dataset|ablation|sota|arXiv|doi|"
        r"verify (?:the )?(?:claim|citation|assertion|statement)|empirical|findings?|published|journal|"
        r"what (?:does|do|did) (?:the )?(?:study|paper|research|literature)|"
        r"based on (?:the )?(?:evidence|literature|papers?))\b",
        re.I,
    )

    # Patterns that confidently signal "chat" — greetings, meta, writing help
    _CHAT_RE = re.compile(
        r"^(?:hi|hello|hey|thanks?|thank you|ok|okay|great|good|sure|"
        r"what(?:'s| is) (?:your name|researchmind)|who are you|"
        r"help me write|proofread|fix grammar|summarize this text|"
        r"translate|what can you do|how do you work)[\s?!.]*$",
        re.I,
    )

    # ---------------------------------------------------------
    # Conversation history
    # ---------------------------------------------------------

    @staticmethod
    def _clean_history(
        history: list[dict[str, Any]] | None,
        limit: int,
    ) -> list[dict[str, str]]:
        """Accept only user/assistant text messages.

        Content is capped at 1500 chars per message (was 4000) to keep
        prompt sizes small and reduce LLM latency on every turn.
        """
        if not history or limit <= 0:
            return []

        cleaned: list[dict[str, str]] = []

        for item in history[-limit:]:
            if not isinstance(item, dict):
                continue

            role = item.get("role")
            content = item.get("content")

            if role not in {"user", "assistant"}:
                continue

            if not isinstance(content, str):
                continue

            content = content.strip()

            if content:
                cleaned.append({
                    "role": role,
                    "content": content[:1500],  # trimmed from 4000 to reduce per-turn token cost
                })

        return cleaned

    @staticmethod
    def _is_follow_up(message: str) -> bool:
        """Identify common short follow-up questions."""
        pattern = (
            r"\b(they|them|their|theirs|these|those|it|its|"
            r"this|that|both|former|latter)\b|"
            r"\bwhat about\b|"
            r"\bhow about\b|"
            r"\bwhy\??$|"
            r"\bexplain more\b|"
            r"\belaborate\b|"
            r"\bmain limitations\b|"
            r"\btheir limitations\b|"
            r"\bcompare them\b"
        )
        return bool(re.search(pattern, message.strip(), re.I))

    @staticmethod
    def _previous_user_question(
        history: list[dict[str, str]],
    ) -> str | None:
        """Find the most recent previous user message."""
        for item in reversed(history):
            if item.get("role") == "user":
                content = item.get("content", "").strip()
                if content:
                    return content[:1500]

        return None

    # ---------------------------------------------------------
    # Qwen request helper
    # ---------------------------------------------------------

    def _qwen(
        self,
        messages: list[dict[str, str]],
        *,
        temperature: float = 0.2,
        max_tokens: int = 700,
        json_mode: bool = False,
    ) -> str:
        """Call the existing local Qwen chat-completions endpoint."""
        body: dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }

        if json_mode:
            body["response_format"] = {"type": "json_object"}

        response = self._session.post(
            self.api_url,
            json=body,
            timeout=self.timeout,
        )
        response.raise_for_status()

        payload = response.json()

        try:
            content = payload["choices"][0]["message"].get("content")
        except (KeyError, IndexError, TypeError) as exc:
            raise RuntimeError(
                "Qwen returned an unexpected chat-completions response."
            ) from exc

        if isinstance(content, str):
            return content.strip()

        # Some compatible servers return content as a list of text blocks.
        if isinstance(content, list):
            text_parts = [
                part["text"]
                for part in content
                if isinstance(part, dict)
                and isinstance(part.get("text"), str)
            ]
            return "\n".join(text_parts).strip()

        return ""

    # ---------------------------------------------------------
    # Intent classification
    # ---------------------------------------------------------

    def classify(
        self,
        message: str,
        history: list[dict[str, str]],
    ) -> dict[str, str]:
        """Classify a message as 'research' or 'chat'.

        Fast path: use compiled regex patterns that cover the vast majority
        of messages without making a network call to the LLM.  Only fall
        back to the LLM for genuinely ambiguous short follow-ups where the
        context is needed.
        """
        # --- 1. Fast research detection (no LLM) ---
        if self._RESEARCH_RE.search(message):
            return {
                "intent": "research",
                "reason": "Message contains explicit research keywords.",
            }

        # --- 2. Fast chat detection (no LLM) ---
        if self._CHAT_RE.match(message.strip()):
            return {
                "intent": "chat",
                "reason": "Message matches a greeting/meta pattern.",
            }

        # --- 3. For short follow-ups check whether we're in a research context ---
        is_follow_up = self._is_follow_up(message)

        history_text = " ".join(
            item["content"][-600:]
            for item in history[-4:]
            if item.get("role") in {"user", "assistant"}
        )
        has_research_context = bool(self._RESEARCH_RE.search(history_text))

        if is_follow_up and has_research_context:
            return {
                "intent": "research",
                "reason": "Follow-up in an ongoing research conversation.",
            }

        # --- 4. Compute the regex fallback before the LLM call ---
        fallback = "chat"

        # --- 5. LLM call only for genuinely ambiguous messages ---
        # Only send the last 4 turns of history (not 8) to cut token cost.
        context = "\n".join(
            f'{item["role"]}: {item["content"][:500]}'
            for item in history[-4:]
        ) or "(no previous messages)"

        prompt = (
            f"Classify the user's latest message for ResearchMind.\n\n"
            f"Choose \"research\" when the answer requires research-paper evidence, "
            f"retrieval from the research corpus, citations, or scientific analysis.\n"
            f"Choose \"chat\" for greetings, ordinary conversation, and writing help.\n\n"
            f"Return ONLY valid JSON: {{\"intent\":\"chat\",\"reason\":\"short reason\"}}\n\n"
            f"History:\n{context}\n\nLatest message:\n{message}\n"
        )

        try:
            raw = self._qwen(
                [
                    {
                        "role": "system",
                        "content": "You are a precise intent classifier. Return a valid JSON object only.",
                    },
                    {"role": "user", "content": prompt},
                ],
                temperature=0,
                max_tokens=60,   # reduced from 120 — only need {"intent":…,"reason":…}
                json_mode=True,
            )

            raw = re.sub(
                r"^```(?:json)?\s*|\s*```$",
                "",
                raw.strip(),
                flags=re.I,
            )

            parsed = json.loads(raw)
            intent = parsed.get("intent")

            if intent not in {"chat", "research"}:
                raise ValueError("Unknown intent returned by classifier.")

            return {
                "intent": intent,
                "reason": str(parsed.get("reason", ""))[:300],
            }

        except (
            requests.RequestException,
            RuntimeError,
            ValueError,
            json.JSONDecodeError,
            TypeError,
        ):
            return {
                "intent": fallback,
                "reason": "Fallback intent classification was used.",
            }

    # ---------------------------------------------------------
    # Research query rewriting
    # ---------------------------------------------------------

    def rewrite_research_query(
        self,
        message: str,
        history: list[dict[str, str]],
    ) -> str:
        """Turn a context-dependent follow-up into a standalone query."""
        if not history:
            return message

        previous_question = self._previous_user_question(history)

        if not previous_question:
            return message

        # Avoid an extra Qwen request for self-contained questions.
        if not self._is_follow_up(message):
            return message

        context = "\n".join(
            f'{item["role"]}: {item["content"][:1200]}'
            for item in history[-8:]
        )

        # Deterministic fallback: even if rewriting fails, retain the topic.
        fallback_query = (
            f"Research topic from the previous question: "
            f"{previous_question}\n"
            f"Follow-up question: {message}"
        )[:1500]

        prompt = f"""Rewrite the latest user message as a standalone
research query using the conversation history.

Rules:
- Resolve references such as "they", "them", "their", "it",
  "those methods", "both", and "their limitations".
- Identify the specific methods, topic, and application being discussed.
- Preserve the actual meaning of the latest question.
- Do not answer the question.
- Do not introduce a new topic.
- Do not invent facts.
- Return one standalone research query only.
- The output must not depend on the reader seeing the history.

Conversation history:
{context}

Latest user message:
{message}

Standalone research query:
"""

        try:
            rewritten = self._qwen(
                [
                    {
                        "role": "system",
                        "content": (
                            "Rewrite follow-up research questions into "
                            "standalone queries. Use the previous user "
                            "question to identify the topic. Return only "
                            "the rewritten query."
                        ),
                    },
                    {"role": "user", "content": prompt},
                ],
                temperature=0,
                max_tokens=180,
            )

            rewritten = rewritten.strip().strip('"').strip("'")

            if not rewritten or len(rewritten) > 1500:
                return fallback_query

            # Reject answers that still contain unresolved references.
            unresolved = re.search(
                r"\b(they|them|their|those methods|these methods|"
                r"both of them|what about it)\b",
                rewritten,
                re.I,
            )

            if unresolved:
                return fallback_query

            return rewritten

        except (
            requests.RequestException,
            RuntimeError,
            ValueError,
            TypeError,
        ):
            # Preserve the previous topic if Qwen is unavailable.
            return fallback_query

    # ---------------------------------------------------------
    # Evidence formatting
    # ---------------------------------------------------------

    @staticmethod
    def _format_sources(evidence: Any) -> list[dict[str, Any]]:
        """Normalize retrieved evidence into API source objects."""
        if not isinstance(evidence, list):
            return []

        sources: list[dict[str, Any]] = []
        seen: set[tuple[str, str]] = set()

        for item in evidence:
            if not isinstance(item, dict):
                continue

            payload = (
                item.get("payload")
                if isinstance(item.get("payload"), dict)
                else {}
            )

            chunk = {**payload, **item}

            text = str(chunk.get("text") or "").strip()
            if not text:
                continue
            document_id = str(chunk.get("document_id") or "")
            chunk_id = str(chunk.get("chunk_id") or "")

            # Prefer stable chunk IDs; use normalized text as a fallback.
            if chunk_id:
                dedupe_key = ("chunk", chunk_id)
            elif text:
                normalized_text = re.sub(r"\s+", " ", text).casefold()
                dedupe_key = ("text", normalized_text)
            else:
                dedupe_key = (
                    "empty",
                    f"{document_id}:{chunk.get('title', '')}",
                )

            if dedupe_key in seen:
                continue

            seen.add(dedupe_key)

            sources.append({
                "rank": len(sources) + 1,
                "title": (
                    chunk.get("title")
                    or chunk.get("filename")
                    or "Untitled paper"
                ),
                "doi": chunk.get("doi"),
                "document_id": chunk.get("document_id"),
                "chunk_id": chunk.get("chunk_id"),
                "section": chunk.get("section"),
                "text": text[:1200],
            })

        return sources

    # ---------------------------------------------------------
    # Main response router
    # ---------------------------------------------------------

    def respond(
        self,
        message: str,
        history: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        """Route a message to research or normal conversational chat."""
        if not isinstance(message, str):
            raise ValueError("Message must be a string.")

        message = message.strip()

        if not message:
            raise ValueError("Message cannot be empty.")

        messages_history = self._clean_history(
            history,
            self.max_history_messages,
        )

        classification = self.classify(
            message,
            messages_history,
        )

        # Research requests go through the existing research pipeline.
        if classification["intent"] == "research":
            clean_msg = message.strip()

            # 1. Handle generic citation verification requests that lack a specific proposition
            if re.match(r"^verify empirical citations( and evidence claims)?( across literature)?\.?$", clean_msg, re.I):
                return {
                    "status": "success",
                    "intent": "citation_verification_guidance",
                    "intent_reason": "User requested citation and empirical claim verification.",
                    "answer": (
                        "### 📋 Empirical Citation & Claim Verification\n\n"
                        "ResearchMind verifies scientific assertions against peer-reviewed literature, "
                        "checks citation fidelity, and evaluates quantitative evidence to prevent hallucinations.\n\n"
                        "To verify a specific claim or citation:\n\n"
                        "1. **Provide a scientific assertion**, for example:\n"
                        "   - `Verify claim: Quantum transfer learning with ResNet-18 achieves 97% accuracy on diabetic retinopathy detection.`\n"
                        "   - `Verify claim: Multimodal fusion of UWF-CFP and OCTA images improves diabetic retinopathy severity grading.`\n"
                        "   - `Verify claim: Ensemble deep learning completely eliminates all false positive diagnoses across every patient cohort.`\n\n"
                        "2. **Or open the Citation Verifier:** Click the **Citation Verifier** tab in the sidebar to run interactive claim audits with evidence support meters, source quotations, and miscitation detection."
                    ),
                    "sources": [],
                    "plan": [
                        "Extract the empirical proposition or cited assertion",
                        "Retrieve dense and sparse evidence passages from academic literature",
                        "Evaluate veracity: Supported, Contradicted, or Empirical Overclaim",
                        "Audit citation fidelity and detect potential miscitations",
                    ],
                    "verification": {
                        "verified": True,
                        "support_score": 1.0,
                        "message": "Citation Verifier is ready to audit your empirical claims.",
                        "checks": [],
                    },
                    "comparison_table": [],
                }

            # 2. Handle explicit claim verification requests
            claim_match = re.match(r"^(?:please\s+)?verify\s+(?:the\s+)?(?:claim|citation|assertion|statement)[:\s]+(.+)$", clean_msg, re.I)
            if claim_match:
                extracted_claim = claim_match.group(1).strip()
                if len(extracted_claim) >= 8:
                    print(f"[AssistantService] Verifying explicit claim: {extracted_claim}")
                    v_res = self.research_pipeline.verify_claim(extracted_claim)

                    verdict_emoji = {
                        "SUPPORTED": "✅",
                        "CONTRADICTED": "❌",
                        "PARTIALLY_SUPPORTED": "⚠️",
                        "UNRESOLVED": "❓",
                    }.get(v_res.get("verdict", "UNRESOLVED"), "🔍")

                    primary = v_res.get("primary_source") or {}
                    pri_title = primary.get("title") or ("No Matching Literature" if v_res.get("corpus_mismatch") else "Retrieved Literature")
                    pri_excerpt = primary.get("excerpt") or ""
                    pri_doi = primary.get("doi")
                    pri_doi_href = (
                        pri_doi if (pri_doi and str(pri_doi).startswith("http"))
                        else f"https://doi.org/{pri_doi}"
                    ) if pri_doi and pri_doi != "N/A" else ""
                    pri_doi_str = f" ([DOI]({pri_doi_href}))" if pri_doi_href else ""

                    conf_pct = int(float(v_res.get("confidence", 0.0) or 0.0) * 100)
                    answer_md = (
                        f"### {verdict_emoji} Claim Verification: [{v_res.get('verdict')} · {conf_pct}% Confidence]\n\n"
                        f"**Claim Evaluated:**\n> *\"{extracted_claim}\"*\n\n"
                        f"**Summary:** {v_res.get('summary', '')}\n\n"
                        f"**Academic Rationale:**\n{v_res.get('rationale', '')}\n\n"
                    )
                    if not v_res.get("corpus_mismatch"):
                        answer_md += (
                            f"**Primary Grounding Source:**\n"
                            f"- **Paper:** *{pri_title}*{pri_doi_str}\n"
                        )
                    if primary.get("section"):
                        answer_md += f"- **Section:** {primary.get('section')}\n"
                    if pri_excerpt:
                        answer_md += f"- **Decisive Excerpt:**\n  > \"{pri_excerpt}\"\n\n"

                    if v_res.get("citation_fidelity"):
                        answer_md += f"**Citation Fidelity Audit:**\n{v_res.get('citation_fidelity')}\n\n"

                    checks = v_res.get("checks", [])
                    if checks:
                        answer_md += "| Proposition | Alignment | Analysis |\n| :--- | :--- | :--- |\n"
                        for chk in checks:
                            sub_c = chk.get("claim", "")
                            sub_v = chk.get("verdict", "")
                            sub_r = chk.get("reason", "")
                            answer_md += f"| {sub_c} | `{sub_v}` | {sub_r} |\n"

                    sources = v_res.get("evidence_sources", [])
                    return {
                        "status": "success",
                        "intent": "claim_verification",
                        "intent_reason": "Empirical claim verification successfully executed.",
                        "answer": answer_md,
                        "sources": sources,
                        "plan": [
                            f"Retrieve literature evidence matching claim: '{extracted_claim[:50]}...'",
                            "Evaluate claim-evidence alignment and fidelity",
                            "Determine empirical veracity: Supported / Contradicted / Overclaim",
                        ],
                        "verification": {
                            "verified": v_res.get("verdict") == "SUPPORTED",
                            "support_score": v_res.get("confidence", 0.85),
                            "message": v_res.get("summary", ""),
                            "checks": checks,
                        },
                        "comparison_table": [],
                    }

            research_query = self.rewrite_research_query(
                message,
                messages_history,
            )

            print(
                "ASSISTANT ORIGINAL QUERY:",
                message,
                flush=True,
            )
            print(
                "ASSISTANT REWRITTEN QUERY:",
                research_query,
                flush=True,
            )

            result = self.research_pipeline.answer_query(
                research_query
            )

            if not isinstance(result, dict):
                raise RuntimeError(
                    "The research pipeline returned an unexpected result."
                )

            answer = str(
                result.get("summary")
                or (
                    "The research pipeline returned evidence "
                    "but no generated summary."
                )
            )

            sources = self._format_sources(
                result.get("results", [])
            )

            return {
                "status": "success",
                "intent": "research",
                "intent_reason": classification["reason"],
                "answer": answer,
                "sources": sources,
                "plan": result.get("plan", []),
                "verification": result.get("verification"),
                "comparison_table": result.get("comparison_table", []),
            }

        # Ordinary chat goes directly to Qwen with conversation history.
        system_prompt = (
            "You are ResearchMind, a helpful conversational AI assistant. "
            "Respond naturally to ordinary chat. Use the supplied history "
            "to understand references and continue the discussion. Do not "
            "claim to have searched papers or verified scientific claims "
            "unless the research workflow was used. Do not invent citations. "
            "If the user requests evidence-based research analysis, answer "
            "through the research workflow when it is classified as research."
        )

        answer = self._qwen(
            [
                {"role": "system", "content": system_prompt},
                *messages_history,
                {"role": "user", "content": message},
            ],
            temperature=0.6,
            max_tokens=600,  # reduced from 900; chat replies don't need 900 tokens
        )

        return {
            "status": "success",
            "intent": "chat",
            "intent_reason": classification["reason"],
            "answer": (
                answer
                or "I couldn't generate a response. Please try again."
            ),
            "sources": [],
            "plan": [],
            "verification": None,
        }
