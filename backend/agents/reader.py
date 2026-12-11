
import json
from pathlib import Path
import requests


class ReaderAgent:
    """Generate a research answer using retrieved evidence."""

    def __init__(self):
        self.api_url = "http://127.0.0.1:8100/v1/chat/completions"
        self.model = "qwen-research"

        # Conservative prompt budget for Qwen's 8192-token context.
        self.max_total_evidence_chars = 4000  # trimmed from 5000 for faster inference
        self.max_chunk_chars = 2000           # trimmed from 2500
        self.max_output_tokens = 1200         # trimmed from 2500 — halves generation time
        self._session = requests.Session()

    def read(self, query: str, evidence: list[dict]) -> str:
        if not evidence:
            return f"No evidence was retrieved for the question: {query}."

        evidence_text = []
        valid_items = []
        total_chars = 0

        for item in evidence[:5]:
            text = (item.get("text") or "").strip()
            if text:
                valid_items.append((item, text))

        for i, (item, text) in enumerate(valid_items, start=1):
            remaining = self.max_total_evidence_chars - total_chars

            if remaining <= 0:
                break

            title = item.get("title") or item.get("filename") or ""
            doc_id = item.get("document_id") or ""

            known_datasets = []
            if doc_id:
                ext_file = Path("data/extractions") / f"{doc_id}_extraction.json"
                if ext_file.is_file():
                    try:
                        ext_data = json.loads(ext_file.read_text(encoding="utf-8")).get("extraction", {})
                        for d in ext_data.get("datasets", []):
                            if isinstance(d, dict) and d.get("name"):
                                d_name = str(d["name"]).strip()
                                if d_name.lower() not in ("null", "none"):
                                    if d.get("size") and str(d["size"]).lower() not in ("null", "none"):
                                        d_name += f" ({d['size']})"
                                    known_datasets.append(d_name)
                    except Exception:
                        pass

            meta_lines = []
            if title:
                meta_lines.append(f"Paper: {title}")
            if known_datasets:
                meta_lines.append(f"Evaluated Datasets: {'; '.join(known_datasets[:3])}")

            meta_header = ("\n".join(meta_lines) + "\n") if meta_lines else ""

            excerpt = text[:min(self.max_chunk_chars, max(100, remaining - len(meta_header)))]

            if len(text) > len(excerpt):
                excerpt += "\n[Excerpt truncated]"

            evidence_text.append(f"[Evidence {i}]\n{meta_header}{excerpt}")
            total_chars += len(excerpt) + len(meta_header)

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
- MANDATORY INLINE CITATIONS: You MUST cite your sources inline using bracketed numbers like [1], [2], or [1, 2] corresponding directly to [Evidence 1], [Evidence 2], etc.
- Every substantive factual claim, methodology description, metric, dataset detail, limitation, or finding MUST be followed immediately by its inline citation (for example: "...achieved an AUC of 0.94 on the benchmark dataset [1]." or "...as identified in multiple studies [1, 2].").
- If the user asks to compare papers, methodologies, or approaches: You MUST include a structured Markdown comparison table with the exact columns: | Paper | Methodology | Dataset | Evaluation metrics | Limitations | and ensure every claim within each cell cites its source paper inline [1], [2].
"""

        try:
            response = self._session.post(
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
                timeout=60,  # generous timeout; planner may run concurrently
            )

            if response.ok:
                result = response.json()
                content = result["choices"][0]["message"]["content"]
                if content:
                    return content.strip()

        except Exception as exc:
            pass

        # Deterministic evidence synthesis fallback
        lines = [f"Synthesizing retrieved evidence for query: '{query}'\n"]
        for i, (item, text) in enumerate(valid_items[:5], start=1):
            title = item.get("title") or item.get("filename") or f"Paper {i}"
            excerpt = text[:280].replace("\n", " ").strip()
            lines.append(f"**[{i}] {title}**: {excerpt} [{i}]")

        return "\n\n".join(lines)
