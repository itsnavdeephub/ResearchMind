import json
import re
import sys
from pathlib import Path

import requests


PROJECT_ROOT = Path(__file__).resolve().parents[2]
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
OUTPUT_DIR = PROJECT_ROOT / "data" / "extractions"

QWEN_URL = "http://127.0.0.1:8100/v1/chat/completions"
QWEN_MODEL = "qwen-research"

# Conservative input size to stay within the local model's context limit.
MAX_SECTION_CHARS = 5500
MAX_OUTPUT_TOKENS = 1400
TIMEOUT_SECONDS = 180


def parse_json_response(content: str) -> dict:
    """Parse JSON returned by Qwen, including JSON inside code fences."""
    content = content.strip()
    content = re.sub(r"^```(?:json)?\s*", "", content, flags=re.IGNORECASE)
    content = re.sub(r"\s*```$", "", content)

    try:
        result = json.loads(content)
    except json.JSONDecodeError:
        start = content.find("{")
        end = content.rfind("}")
        if start == -1 or end <= start:
            raise ValueError("Qwen did not return a valid JSON object.")
        result = json.loads(content[start:end + 1])

    if not isinstance(result, dict):
        raise ValueError("Qwen response must be a JSON object.")

    return result


def split_sections(sections: list) -> list:
    """Split long sections and group small sections into bounded requests."""
    units = []

    for section in sections:
        title = str(section.get("title") or "Untitled section")
        content = str(section.get("content") or "").strip()

        if not content:
            continue

        # Split unusually long sections while retaining their heading.
        for start in range(0, len(content), MAX_SECTION_CHARS):
            part = content[start:start + MAX_SECTION_CHARS]
            units.append({
                "section": title,
                "part": start // MAX_SECTION_CHARS + 1,
                "text": part,
            })

    groups = []
    current = []
    current_size = 0

    for unit in units:
        unit_size = len(unit["text"]) + len(unit["section"]) + 40

        if current and current_size + unit_size > MAX_SECTION_CHARS:
            groups.append(current)
            current = []
            current_size = 0

        current.append(unit)
        current_size += unit_size

    if current:
        groups.append(current)

    return groups


def extract_from_group(title: str, group: list, group_number: int) -> dict:
    paper_text = "\n\n".join(
        f"SECTION: {unit['section']} (part {unit['part']})\n{unit['text']}"
        for unit in group
    )

    prompt = f"""
You are extracting research information from an academic paper.

Paper title: {title}

Use ONLY the supplied paper text. Do not invent information or use outside
knowledge. If information is missing, return an empty list or null.
Distinguish actual results from background claims and proposed future work.
Keep numerical values and units exactly as reported when possible.
Evidence quotes must be short, copied verbatim from the supplied text, and
associated with the section heading. Never fabricate a quote.

Return ONLY one valid JSON object with this structure:
{{
  "datasets": [
    {{
      "name": "dataset name or description",
      "size": "reported size/count or null",
      "sources": ["data sources or institutions"],
      "subjects_or_variables": ["reported subjects, variables, or classes"],
      "split_or_usage": "training/testing/validation/use or null",
      "details": "other relevant dataset details",
      "evidence": [
        {{"section": "section heading", "quote": "exact short quote"}}
      ]
    }}
  ],
  "methods": [
    {{
      "name": "method, model, algorithm, or experimental approach",
      "details": "how it was used",
      "parameters": ["reported parameters, settings, or hyperparameters"],
      "evidence": [
        {{"section": "section heading", "quote": "exact short quote"}}
      ]
    }}
  ],
  "findings": [
    {{
      "claim": "specific result or conclusion",
      "values": ["reported quantitative result, if any"],
      "evidence": [
        {{"section": "section heading", "quote": "exact short quote"}}
      ]
    }}
  ],
  "explicit_limitations": [
    {{
      "description": "limitation explicitly stated by the authors for this study",
      "evidence": [
        {{"section": "section heading", "quote": "exact short quote"}}
      ]
    }}
  ],
  "observed_failure_cases": [
    {{
      "description": "specific weakness or underperformance observed in this study's results",
      "evidence": [
        {{"section": "section heading", "quote": "exact short quote"}}
      ]
    }}
  ]
}}

Use empty lists when this text segment contains no relevant information.
Extract only what this segment supports; another segment may contain more.

STRICT SCIENTIFIC ATTRIBUTION RULES:
- Report this paper's own methods, datasets, experiments, findings, and limitations.
- Do not describe background methods or related work as methods used by the authors.
- Consolidate descriptions of the same real dataset or method where possible.
- Findings must be actual results or conclusions, not general background claims.
- explicit_limitations must be limitations the authors explicitly attribute to this study.
- observed_failure_cases must be specific weaknesses demonstrated by this study's results.
- Do not classify general problems with previous work as limitations of this paper.
- Do not infer a limitation solely because a test condition differs from training.
- Every item must have at least one short, verbatim quote from PAPER TEXT.
- If no exact supporting quote is available, omit the item.
- Use the supplied section headings; do not invent section names.

PAPER TEXT:
{paper_text}
"""

    response = requests.post(
        QWEN_URL,
        json={
            "model": QWEN_MODEL,
            "messages": [
                {
                    "role": "system",
                    "content": (
                        "You are a careful scientific information extractor. "
                        "Return valid JSON only and never invent evidence."
                    ),
                },
                {"role": "user", "content": prompt},
            ],
            "temperature": 0.1,
            "max_tokens": MAX_OUTPUT_TOKENS,
        },
        timeout=TIMEOUT_SECONDS,
    )
    response.raise_for_status()

    payload = response.json()
    content = payload["choices"][0]["message"]["content"]
    return parse_json_response(content)


def deduplicate(items: list, key_fields: tuple) -> list:
    """Remove repeated entries without discarding distinct evidence."""
    result = []
    seen = set()

    for item in items:
        if not isinstance(item, dict):
            continue

        key = tuple(
            json.dumps(item.get(field), sort_keys=True, ensure_ascii=False)
            for field in key_fields
        )

        if key not in seen:
            seen.add(key)
            result.append(item)

    return result


def validate_evidence(items: list, source_sections: list) -> list:
    """Validate quotes against the original section cited by the model."""
    import re
    import difflib

    def normalize(value: str) -> str:
        value = re.sub(r"<[^>]+>", "", str(value or ""))
        value = re.sub(r"\s+", " ", value).strip().casefold()
        value = re.sub(r"\s*\(part\s+\d+\)\s*$", "", value)
        return value.strip(" .:-")

    sections_by_title = {}
    for section in source_sections:
        title = str(section.get("title") or "").strip()
        content = " ".join(str(section.get("content") or "").split())
        if title and content:
            sections_by_title.setdefault(normalize(title), []).append(
                (title, content)
            )

    normalized_titles = list(sections_by_title.keys())
    validated = []

    for item in items:
        if not isinstance(item, dict):
            continue

        valid_evidence = []

        for evidence in item.get("evidence", []):
            if not isinstance(evidence, dict):
                continue

            quote = " ".join(str(evidence.get("quote") or "").split())
            cited_heading = str(evidence.get("section") or "").strip()
            heading_key = normalize(cited_heading)
            quote_key = normalize(quote)

            if len(quote) < 20 or not heading_key or not quote_key:
                continue

            # Prefer an exact normalized heading match.
            matched_key = heading_key if heading_key in sections_by_title else None

            # Permit small heading differences, but do not guess among
            # ambiguous matches.
            if matched_key is None:
                matches = difflib.get_close_matches(
                    heading_key, normalized_titles, n=2, cutoff=0.88
                )
                if len(matches) == 1:
                    matched_key = matches[0]

            if matched_key is None:
                continue

            for original_title, content in sections_by_title[matched_key]:
                normalized_content = normalize(content)
                if quote_key in normalized_content:
                    valid_evidence.append({
                        "section": original_title,
                        "quote": quote,
                    })
                    break

        if valid_evidence:
            item["evidence"] = valid_evidence
            validated.append(item)

    return validated

def extract_paper(document_id: str) -> Path:
    source_path = PROCESSED_DIR / f"{document_id}.json"

    if not source_path.is_file():
        raise FileNotFoundError(f"Processed paper not found: {source_path}")

    document = json.loads(source_path.read_text(encoding="utf-8"))
    title = document.get("title") or document.get("filename") or document_id
    sections = document.get("sections") or []

    if not sections:
        raise ValueError("The processed document has no sections to extract.")

    groups = split_sections(sections)
    if not groups:
        raise ValueError("No non-empty section text was found.")

    print(f"Paper: {title}")
    print(f"Sections: {len(sections)}")
    print(f"Qwen extraction requests: {len(groups)}")

    combined = {
        "datasets": [],
        "methods": [],
        "findings": [],
        "explicit_limitations": [],
        "observed_failure_cases": [],
    }

    for index, group in enumerate(groups, start=1):
        print(f"Processing segment {index}/{len(groups)}...")
        extracted = extract_from_group(title, group, index)

        for field in combined:
            values = extracted.get(field, [])
            if isinstance(values, list):
                combined[field].extend(
                    item for item in values if isinstance(item, dict)
                )

    # Verify evidence against the original full-text sections first.
    for field in combined:
        combined[field] = validate_evidence(combined[field], sections)

    combined["datasets"] = deduplicate(
        combined["datasets"], ("name", "size")
    )
    combined["methods"] = deduplicate(
        combined["methods"], ("name",)
    )
    combined["findings"] = deduplicate(
        combined["findings"], ("claim",)
    )
    combined["explicit_limitations"] = deduplicate(
        combined["explicit_limitations"], ("description",)
    )
    combined["observed_failure_cases"] = deduplicate(
        combined["observed_failure_cases"], ("description",)
    )

    output = {
        "document_id": document.get("document_id", document_id),
        "title": title,
        "source_file": str(source_path.relative_to(PROJECT_ROOT)),
        "extraction_model": QWEN_MODEL,
        "source_sections": len(sections),
        "segments_processed": len(groups),
        "extraction": combined,
    }

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    output_path = OUTPUT_DIR / f"{document_id}_extraction.json"
    output_path.write_text(
        json.dumps(output, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    print("\nExtraction completed.")
    print(f"Saved to: {output_path}")
    for field, items in combined.items():
        print(f"{field.capitalize()}: {len(items)}")

    return output_path


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print(
            "Usage: python -m backend.agents.research_extractor "
            "<document_id>"
        )
        sys.exit(2)

    try:
        extract_paper(sys.argv[1])
    except Exception as exc:
        print(f"Extraction failed: {exc}", file=sys.stderr)
        sys.exit(1)
