"""Research Gap Analyzer Agent for ResearchMind.

Analyzes cross-paper literature (combining locally uploaded/processed papers
with live academic papers discovered from OpenAlex & arXiv) to systematically
detect methodological gaps, benchmark & dataset deficiencies, unaddressed limitations,
and generate novel, testable research hypotheses and experiment blueprints.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Any

import json_repair
import requests


PROJECT_ROOT = Path(__file__).resolve().parents[2]
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
EXTRACTIONS_DIR = PROJECT_ROOT / "data" / "extractions"

QWEN_URL = "http://127.0.0.1:8100/v1/chat/completions"
QWEN_MODEL = "qwen-research"
MAX_OUTPUT_TOKENS = 3500
TIMEOUT_SECONDS = 180


class GapAnalyzer:
    """Intelligent agent that analyzes literature to uncover research gaps."""

    def __init__(self, api_url: str = QWEN_URL, model: str = QWEN_MODEL):
        self.api_url = api_url
        self.model = model

    @staticmethod
    def load_local_extractions(document_ids: list[str] | None = None) -> list[dict[str, Any]]:
        """Load saved extraction JSON files for processed papers."""
        if not EXTRACTIONS_DIR.exists():
            return []

        extractions = []
        target_files = (
            [EXTRACTIONS_DIR / f"{doc_id}_extraction.json" for doc_id in document_ids]
            if document_ids
            else list(EXTRACTIONS_DIR.glob("*_extraction.json"))
        )

        for path in target_files:
            if not path.is_file():
                continue
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
                extractions.append(data)
            except Exception:
                continue

        return extractions

    @staticmethod
    def load_processed_papers(document_ids: list[str] | None = None) -> list[dict[str, Any]]:
        """Load processed papers from data/processed/*.json."""
        if not PROCESSED_DIR.exists():
            return []

        papers = []
        target_files = (
            [PROCESSED_DIR / f"{doc_id}.json" for doc_id in document_ids]
            if document_ids
            else list(PROCESSED_DIR.glob("*.json"))
        )

        for path in target_files:
            if not path.is_file():
                continue
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
                doc_id = data.get("document_id") or path.stem
                title = data.get("title") or data.get("filename") or doc_id
                sections = data.get("sections") or []
                abstract = ""
                for sec in sections:
                    if "abstract" in str(sec.get("title", "")).lower():
                        abstract = sec.get("content", "")
                        break
                if not abstract and sections:
                    abstract = sections[0].get("content", "")[:1200]

                papers.append({
                    "document_id": doc_id,
                    "title": title,
                    "source": "Uploaded / Processed",
                    "abstract": abstract,
                    "sections_count": len(sections),
                })
            except Exception:
                continue

        return papers

    def analyze(
        self,
        topic: str,
        papers: list[dict[str, Any]],
        extractions: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        """Perform comprehensive gap analysis across provided papers and extractions."""
        if not papers and not extractions:
            return {
                "topic": topic,
                "summary": "No literature or papers were provided for gap analysis.",
                "gaps": [],
                "hypotheses": [],
                "experiment_proposals": [],
                "analyzed_papers": [],
            }

        # Build structured literature representation for the prompt
        paper_summaries = []
        for i, p in enumerate(papers[:12], start=1):
            title = p.get("title") or f"Paper {i}"
            source = p.get("source") or "Academic Source"
            year = p.get("publication_year") or p.get("year") or ""
            abstract = (p.get("abstract") or "").strip()
            if len(abstract) > 1000:
                abstract = abstract[:1000] + "..."

            summary_item = f"[{i}] \"{title}\" ({source} {year})\nAbstract: {abstract}"
            paper_summaries.append(summary_item)

        extraction_summaries = []
        if extractions:
            for ext in extractions[:8]:
                title = ext.get("title") or ext.get("document_id") or "Paper"
                ext_data = ext.get("extraction") or {}
                datasets = [d.get("name") or d.get("canonical_name") for d in ext_data.get("datasets", []) if isinstance(d, dict)]
                methods = [m.get("name") for m in ext_data.get("methods", []) if isinstance(m, dict)]
                limitations = [l.get("description") for l in ext_data.get("explicit_limitations", []) if isinstance(l, dict)]
                failures = [f.get("description") for f in ext_data.get("observed_failure_cases", []) if isinstance(f, dict)]

                # Match extraction title to literature corpus index [1]..[N]
                match_num = None
                for i, p in enumerate(papers[:12], start=1):
                    p_title = (p.get("title") or "").strip().lower()
                    p_doc_id = (p.get("document_id") or "").strip().lower()
                    e_title = str(title).strip().lower()
                    if (p_title and p_title in e_title) or (e_title and e_title in p_title) or (p_doc_id and p_doc_id in e_title):
                        match_num = i
                        break

                header_label = f"[{match_num}] \"{title}\"" if match_num else f"\"{title}\""
                item_str = f"EXTRACTION FOR {header_label}:\n"
                if datasets:
                    item_str += f"  - Evaluated Datasets: {', '.join(filter(None, datasets))}\n"
                if methods:
                    item_str += f"  - Methods/Architectures: {', '.join(filter(None, methods[:5]))}\n"
                if limitations:
                    item_str += f"  - Author-Acknowledged Limitations: {'; '.join(filter(None, limitations))}\n"
                if failures:
                    item_str += f"  - Observed Failure Modes: {'; '.join(filter(None, failures))}\n"
                extraction_summaries.append(item_str)

        prompt = f"""You are the Principal Research Gap Analyst for ResearchMind.
Analyze the following academic papers and extracted empirical data on the research topic:
TOPIC: "{topic}"

LITERATURE CORPUS:
{chr(10).join(paper_summaries)}

{chr(10).join(extraction_summaries) if extraction_summaries else ""}

TASK:
Synthesize the state-of-the-art across these papers and conduct an exhaustive Research Gap Analysis.
Identify unaddressed scientific problems, dataset/benchmark deficiencies, methodological oversights, and author limitations.
Then, propose actionable scientific hypotheses and concrete experiment designs to bridge those gaps.

CRITICAL INLINE CITATION INSTRUCTIONS:
- You MUST reference the literature using bracketed inline numerical citations like [1], [2], [3], or [1, 2] corresponding directly to the numbered papers [1] to [{len(paper_summaries)}] in the LITERATURE CORPUS above.
- In "summary": integrate inline citations [1], [2] throughout every paragraph to ground your synthesis in the literature.
- In "gaps": cite the specific paper(s) using [1], [2] within each "description", and format "evidence_sources" with bracketed numbers, e.g. ["[1] Paper Title", "[2] Paper Title"].
- In "hypotheses": use inline citations [1], [2] in "hypothesis" and "rationale" when referencing existing methodologies or baseline shortcomings.
- In "experiment_proposals": use inline citations [1], [2] in "objective" and "baselines_to_compare".

Return ONLY a valid JSON object with the following exact schema:
{{
  "topic": "{topic}",
  "summary": "2-3 paragraphs synthesizing the current state of the art with inline numerical citations such as [1], [2].",
  "gaps": [
    {{
      "category": "Methodological Gap" | "Dataset & Evaluation Gap" | "Limitation & Failure Case" | "Theoretical & Architectural Gap",
      "title": "Clear concise gap title",
      "description": "Comprehensive explanation of what is missing or suboptimal with inline citations [1], [2].",
      "severity": "High" | "Medium" | "Low",
      "evidence_sources": ["[1] Title of paper supporting this gap"],
      "evidence_quotes": ["Short relevant quotes or reported findings illustrating the gap"]
    }}
  ],
  "hypotheses": [
    {{
      "title": "Concise hypothesis title",
      "hypothesis": "Testable, falsifiable scientific hypothesis citing baseline limitations [1].",
      "target_gap": "Reference to the specific gap title above",
      "rationale": "Theoretical or empirical reason why this proposed approach outperforms existing methods [1], [2]."
    }}
  ],
  "experiment_proposals": [
    {{
      "title": "Experiment blueprint title",
      "objective": "What core research question or gap this experiment validates [1]",
      "proposed_method": "Detailed architecture, quantum/classical setup, loss function, or algorithm",
      "benchmarks_or_datasets": ["List of benchmark datasets to evaluate on"],
      "baselines_to_compare": ["[1] Baseline model name / paper title"],
      "evaluation_metrics": ["Quantitative evaluation metrics, e.g., F1, AUC, latency, robustness"]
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
                                "You are an expert scientific researcher and gap analyzer. "
                                "Always output valid JSON only. Be critical, rigorous, and constructive."
                            ),
                        },
                        {"role": "user", "content": prompt},
                    ],
                    "temperature": 0.2,
                    "max_tokens": MAX_OUTPUT_TOKENS,
                },
                timeout=TIMEOUT_SECONDS,
            )
            response.raise_for_status()

            payload = response.json()
            raw_content = payload["choices"][0]["message"]["content"]
            parsed = self._parse_json(raw_content)

            # Attach metadata of analyzed papers matching [1]..[N]
            parsed["analyzed_papers"] = [
                {
                    "index": i,
                    "title": p.get("title"),
                    "source": p.get("source"),
                    "year": p.get("publication_year") or p.get("year"),
                    "landing_page": p.get("landing_page"),
                    "pdf_url": p.get("pdf_url"),
                    "document_id": p.get("document_id"),
                }
                for i, p in enumerate(papers[:12], start=1)
            ]
            return parsed

        except Exception as exc:
            print(f"Error during gap analysis: {exc}", file=sys.stderr)
            return {
                "topic": topic,
                "summary": f"Gap analysis could not be completed: {str(exc)}",
                "gaps": [],
                "hypotheses": [],
                "experiment_proposals": [],
                "analyzed_papers": [],
            }

    @staticmethod
    def _parse_json(content: str) -> dict[str, Any]:
        """Robustly parse and repair LLM JSON outputs."""
        content = content.strip()
        content = re.sub(r"^```(?:json)?\s*", "", content, flags=re.IGNORECASE)
        content = re.sub(r"\s*```$", "", content)

        try:
            res = json.loads(content)
            if isinstance(res, dict):
                return res
        except Exception:
            pass

        start = content.find("{")
        end = content.rfind("}")
        if start != -1 and end > start:
            try:
                res = json.loads(content[start:end + 1])
                if isinstance(res, dict):
                    return res
            except Exception:
                pass

        try:
            target = content[start:] if start != -1 else content
            repaired = json_repair.repair_json(target, return_objects=True)
            if isinstance(repaired, dict):
                return repaired
        except Exception as exc:
            print(f"Warning: json_repair error in gap analyzer: {exc}", file=sys.stderr)

        return {
            "summary": "Parsing error occurred while processing model output.",
            "gaps": [],
            "hypotheses": [],
            "experiment_proposals": [],
        }


# Backward-compatible method alias
GapAnalyzer.detect_gaps = lambda self, query, evidence: [
    g.get("title", "")
    for g in self.analyze(query, [{"title": "Retrieved Evidence", "abstract": str(evidence)}]).get("gaps", [])
]
