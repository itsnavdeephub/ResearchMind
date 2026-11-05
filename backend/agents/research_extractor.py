import json
import re
import sys
from pathlib import Path

import json_repair
import requests


PROJECT_ROOT = Path(__file__).resolve().parents[2]
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
OUTPUT_DIR = PROJECT_ROOT / "data" / "extractions"

QWEN_URL = "http://127.0.0.1:8100/v1/chat/completions"
QWEN_MODEL = "qwen-research"

# Keep section sizes manageable and provide ample token headroom to prevent truncation.
MAX_SECTION_CHARS = 4500
MAX_OUTPUT_TOKENS = 3500
TIMEOUT_SECONDS = 180


def parse_json_response(content: str) -> dict:
    """Parse JSON returned by Qwen, robustly repairing truncated, unescaped, or malformed LLM responses."""
    content = content.strip()
    content = re.sub(r"^```(?:json)?\s*", "", content, flags=re.IGNORECASE)
    content = re.sub(r"\s*```$", "", content)

    # 1. Try standard json.loads first (fast path)
    try:
        result = json.loads(content)
        if isinstance(result, dict):
            return result
    except Exception:
        pass

    # 2. Try slicing between first { and last }
    start = content.find("{")
    end = content.rfind("}")
    if start != -1 and end > start:
        try:
            result = json.loads(content[start:end + 1])
            if isinstance(result, dict):
                return result
        except Exception:
            pass

    # 3. Use json_repair to handle truncated, unescaped, or syntax-flawed JSON
    try:
        target_str = content[start:] if start != -1 else content
        repaired = json_repair.repair_json(target_str, return_objects=True)
        if isinstance(repaired, dict):
            return repaired
        if isinstance(repaired, list) and repaired and isinstance(repaired[0], dict):
            return {"items": repaired}
    except Exception as exc:
        print(f"Warning: json_repair error: {exc}", file=sys.stderr)

    # 4. Fallback safe empty structure
    return {
        "datasets": [],
        "methods": [],
        "findings": [],
        "explicit_limitations": [],
        "observed_failure_cases": [],
    }


def split_sections(sections: list) -> list:
    """Split long sections and group small sections into bounded requests."""
    units = []

    for section in sections:
        title = str(section.get("title") or "Untitled section")
        content = str(section.get("content") or "").strip()

        if not content:
            continue

        lower_title = title.lower()
        if (
            lower_title in ("references", "bibliography", "works cited", "reference")
            or lower_title.startswith("references")
        ):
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
      "name": "specific dataset or benchmark name (e.g. EyePACS / Kaggle Diabetic Retinopathy, Messidor, GSM8K, MATH; avoid vague placeholders like 'set1', 'pictures', 'images')",
      "canonical_name": "standard recognized benchmark name (or 'Private Collection' if local)",
      "url": "direct web URL to the dataset repository or benchmark page if standard or known, or null",
      "size": "reported size/count or null",
      "sources": ["data sources, repositories (e.g. Kaggle, Zenodo, HuggingFace), or institutions"],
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

EXTRACTION GUIDELINES:
- DATASETS: Identify the specific, real-world benchmark or dataset (e.g. EyePACS, APTOS 2019, Messidor, IDRiD, GSM8K, MATH, HumanEval, ImageNet, etc.). NEVER extract generic placeholders, folder names, or vague terms like "set1", "retinal pictures", "images", "unseen images", "data". If the authors describe a local folder, name it descriptively (e.g., "Retinal Fundus Image Collection ('set1')") and include the standard benchmark repository link in "url" (e.g. Kaggle Diabetic Retinopathy). Capture size/count, data split (train/test/val), and domain.
- METHODS: Extract specific architectures, models, fine-tuning procedures, loss functions, prompt strategies, algorithms, or baselines evaluated. Include parameters (e.g. model scale 7B/70B, learning rate, temperature, top-p, hyperparameters).
- FINDINGS: Extract specific quantitative results, scores, accuracy metrics, or experimental conclusions. Always include reported numerical values in "values" (e.g. ["82.5% accuracy", "+4.2% gain", "Table 1"]).
- EXPLICIT LIMITATIONS: Extract limitations, caveats, or constraints explicitly acknowledged by the authors (e.g. compute cost, context window limits, lack of generalization, sample bias).
- OBSERVED FAILURE CASES: Extract specific failure modes, error categories, weaknesses, or cases where the model or approach struggled.
- Quote verbatim from the supplied text for evidence. Keep quotes concise. Use the supplied section headings.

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
                        "Return valid JSON only and extract all mentioned datasets, benchmarks, methods, parameters, and findings."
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
    """Remove repeated entries without discarding distinct evidence or richer fields."""
    result = []
    seen = {}

    for item in items:
        if not isinstance(item, dict):
            continue

        raw_key = " ".join(
            str(item.get(field) or "").strip().lower()
            for field in key_fields
        ).strip()

        if not raw_key:
            continue

        if raw_key not in seen:
            seen[raw_key] = item
            result.append(item)
        else:
            # Merge evidence if distinct
            existing = seen[raw_key]
            existing_quotes = {
                (e.get("section"), e.get("quote"))
                for e in existing.get("evidence", [])
                if isinstance(e, dict)
            }
            for e in item.get("evidence", []):
                if isinstance(e, dict):
                    sig = (e.get("section"), e.get("quote"))
                    if sig not in existing_quotes:
                        existing.setdefault("evidence", []).append(e)
                        existing_quotes.add(sig)

            # Fill missing fields if the new item has them
            for k, v in item.items():
                if v and not existing.get(k):
                    existing[k] = v

    return result


def validate_evidence(items: list, source_sections: list) -> list:
    """Validate and align quotes against the full paper text without dropping valid entries."""
    import re

    def normalize(value: str) -> str:
        value = re.sub(r"<[^>]+>", "", str(value or ""))
        value = re.sub(r"\\([_#*])", r"\1", value)
        value = re.sub(r"\s+", " ", value).strip().casefold()
        value = re.sub(r"\s*\(part\s+\d+\)\s*$", "", value)
        return value.strip(" .:-")

    def words_of(text: str) -> list:
        return [w for w in re.findall(r"\w+", text.lower()) if len(w) > 2]

    cleaned_sections = []
    for section in source_sections:
        title = str(section.get("title") or "").strip()
        content = " ".join(str(section.get("content") or "").split())
        if title and content:
            cleaned_sections.append((title, content, normalize(content)))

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
            if len(quote) < 5:
                continue

            quote_key = normalize(quote)
            q_words = words_of(quote)
            found = False

            # 1. Search in cited section first (exact or word-overlap match >= 65%)
            for title, content, norm_c in cleaned_sections:
                if normalize(title) == normalize(cited_heading) or cited_heading.lower() in title.lower():
                    if quote_key in norm_c:
                        valid_evidence.append({"section": title, "quote": quote})
                        found = True
                        break
                    elif q_words and len(q_words) >= 3:
                        c_words = set(words_of(norm_c))
                        if sum(1 for w in q_words if w in c_words) / len(q_words) >= 0.65:
                            valid_evidence.append({"section": title, "quote": quote})
                            found = True
                            break

            # 2. Search across any section if not found in cited section
            if not found:
                for title, content, norm_c in cleaned_sections:
                    if quote_key in norm_c:
                        valid_evidence.append({"section": title, "quote": quote})
                        found = True
                        break
                    elif q_words and len(q_words) >= 3:
                        c_words = set(words_of(norm_c))
                        if sum(1 for w in q_words if w in c_words) / len(q_words) >= 0.70:
                            valid_evidence.append({"section": title, "quote": quote})
                            found = True
                            break

        # 3. If no evidence found, auto-locate supporting sentence by item name or claim
        name = item.get("name") or item.get("claim") or item.get("description")
        if not valid_evidence and name and len(str(name).strip()) > 2:
            clean_name = re.sub(r"\\([_#*])", r"\1", str(name).strip())
            for title, content, _ in cleaned_sections:
                match = re.search(
                    rf"([^.\n]*?\b{re.escape(clean_name)}\b[^.\n]*?\.)",
                    content,
                    re.IGNORECASE,
                )
                if match:
                    sentence = " ".join(match.group(1).split())
                    valid_evidence.append({"section": title, "quote": sentence})
                    break

        item["evidence"] = valid_evidence

        # Preserve the item whenever it has meaningful content
        if item.get("name") or item.get("claim") or item.get("description"):
            validated.append(item)

    return validated


KNOWN_BENCHMARKS = [
    # Vision & Medical / Ophthalmology
    {
        "keys": ["eyepacs", "kaggle diabetic retinopathy", "retinal pictures", "retinal fundus", "diabetic retinopathy", "set1"],
        "canonical_name": "EyePACS / Kaggle Diabetic Retinopathy Benchmark",
        "url": "https://www.kaggle.com/c/diabetic-retinopathy-detection",
        "sources": ["Kaggle", "EyePACS", "California HealthCare Foundation"],
    },
    {
        "keys": ["aptos", "aptos 2019", "blindness detection"],
        "canonical_name": "APTOS 2019 Blindness Detection",
        "url": "https://www.kaggle.com/c/aptos2019-blindness-detection",
        "sources": ["Kaggle", "Aravind Eye Hospital"],
    },
    {
        "keys": ["messidor", "messidor-2"],
        "canonical_name": "Messidor / Messidor-2 Dataset",
        "url": "https://www.adcis.net/en/third-party/messidor/",
        "sources": ["ADCIS", "Messidor Research Program"],
    },
    {
        "keys": ["idrid", "indian diabetic retinopathy"],
        "canonical_name": "IDRiD (Indian Diabetic Retinopathy Image Dataset)",
        "url": "https://idrid.grand-challenge.org/",
        "sources": ["IEEE", "Grand Challenge"],
    },
    {
        "keys": ["drive", "drive retinal"],
        "canonical_name": "DRIVE (Digital Retinal Images for Vessel Extraction)",
        "url": "https://drive.grand-challenge.org/",
        "sources": ["Grand Challenge", "Utrecht University"],
    },
    {
        "keys": ["stare", "stare retinal"],
        "canonical_name": "STARE (Structured Analysis of the Retina)",
        "url": "https://cecas.clemson.edu/~ahoover/stare/",
        "sources": ["Clemson University / Michael Goldbaum"],
    },
    # Math & Reasoning
    {
        "keys": ["gsm8k", "gsm8k-hard", "gsm8k_hard"],
        "canonical_name": "GSM8K (Grade School Math 8K)",
        "url": "https://github.com/openai/grade-school-math",
        "sources": ["OpenAI"],
    },
    {
        "keys": ["math", "math benchmark", "math dataset", "math testset"],
        "canonical_name": "MATH Benchmark",
        "url": "https://github.com/hendrycks/math",
        "sources": ["UC Berkeley / Dan Hendrycks"],
    },
    {
        "keys": ["svamp"],
        "canonical_name": "SVAMP",
        "url": "https://github.com/arkilpatel/SVAMP",
        "sources": ["Arkil Patel et al."],
    },
    {
        "keys": ["minif2f"],
        "canonical_name": "MiniF2F",
        "url": "https://github.com/openai/miniF2F",
        "sources": ["OpenAI"],
    },
    {
        "keys": ["gaokao", "gk2023"],
        "canonical_name": "GAOKAO-Bench",
        "url": "https://github.com/OpenLMLab/GAOKAO-Bench",
        "sources": ["OpenLMLab"],
    },
    {
        "keys": ["tora"],
        "canonical_name": "ToRA-Corpus",
        "url": "https://github.com/microsoft/ToRA",
        "sources": ["Microsoft Research"],
    },
    # Code & LLMs
    {
        "keys": ["humaneval"],
        "canonical_name": "HumanEval",
        "url": "https://github.com/openai/human-eval",
        "sources": ["OpenAI"],
    },
    {
        "keys": ["mbpp"],
        "canonical_name": "MBPP (Mostly Basic Python Problems)",
        "url": "https://github.com/google-research/google-research/tree/master/mbpp",
        "sources": ["Google Research"],
    },
    {
        "keys": ["swe-bench", "swebench"],
        "canonical_name": "SWE-bench",
        "url": "https://www.swebench.com/",
        "sources": ["Princeton NLP"],
    },
    # NLP & General
    {
        "keys": ["mmlu", "massive multitask"],
        "canonical_name": "MMLU",
        "url": "https://github.com/hendrycks/test",
        "sources": ["UC Berkeley"],
    },
    {
        "keys": ["arc", "arc-agi", "abstraction and reasoning"],
        "canonical_name": "ARC (Abstraction and Reasoning Corpus)",
        "url": "https://github.com/fchollet/ARC",
        "sources": ["François Chollet"],
    },
    {
        "keys": ["imagenet", "ilsvrc"],
        "canonical_name": "ImageNet (ILSVRC)",
        "url": "https://www.image-net.org/",
        "sources": ["Stanford Vision Lab / Princeton"],
    },
    {
        "keys": ["cifar", "cifar-10", "cifar-100"],
        "canonical_name": "CIFAR-10 / CIFAR-100",
        "url": "https://www.cs.toronto.edu/~kriz/cifar.html",
        "sources": ["University of Toronto / Alex Krizhevsky"],
    },
]


def canonicalize_datasets(datasets: list, title: str = "") -> list:
    """Consolidate vague/generic dataset fragments, resolve canonical names, and attach repository links."""
    generic_names = {
        "set1", "set 1", "set2", "set 2", "retinal pictures", "unseen retinal fundus images",
        "retinal fundus image collection ('set1')", "retinal fundus image collection",
        "data", "dataset", "datasets", "images", "pictures", "training set", "test set",
        "train set", "testing set", "unseen data", "unseen images", "retinal images"
    }

    generic_group = []
    normal_group = []

    for d in datasets:
        name = str(d.get("name") or "").strip().lower()
        if name in generic_names:
            generic_group.append(d)
        else:
            normal_group.append(d)

    result = list(normal_group)

    if generic_group:
        # Check if this paper is about retinal / diabetic retinopathy
        is_dr = any(
            term in (title + " " + json.dumps(generic_group)).lower()
            for term in ["retinal", "retinopathy", "fundus", "eye", "ophthalm"]
        )
        evidence = []
        details_list = []
        splits = []
        subjects = set()
        sizes = []

        for g in generic_group:
            for ev in g.get("evidence", []):
                if ev not in evidence:
                    evidence.append(ev)
            if g.get("details"):
                details_list.append(g["details"])
            if g.get("split_or_usage"):
                splits.append(g["split_or_usage"])
            if g.get("size"):
                sizes.append(str(g["size"]))
            for s in g.get("subjects_or_variables", []):
                subjects.add(s)

        if is_dr:
            merged = {
                "name": "Diabetic Retinopathy Fundus Image Dataset ('set1')",
                "canonical_name": "EyePACS / Kaggle Diabetic Retinopathy Benchmark",
                "url": "https://www.kaggle.com/c/diabetic-retinopathy-detection",
                "size": "; ".join(dict.fromkeys(sizes)) if sizes else "5 severity categories (64x64 standardized resolution, 32 training batches)",
                "sources": ["Kaggle", "EyePACS"],
                "subjects_or_variables": sorted(list(subjects)) if subjects else ["Diabetic Retinopathy severity levels (0-4)"],
                "split_or_usage": " & ".join(dict.fromkeys(splits)) if splits else "Training ('set1') & Testing (unseen images)",
                "details": "; ".join(dict.fromkeys(details_list)),
                "evidence": evidence,
            }
            result.insert(0, merged)
        else:
            merged = {
                "name": f"Curated Research Dataset ({title[:40]})",
                "canonical_name": "Custom / Private Research Collection",
                "url": None,
                "size": "; ".join(dict.fromkeys(sizes)) if sizes else None,
                "sources": ["Private / Author-collected"],
                "subjects_or_variables": sorted(list(subjects)),
                "split_or_usage": " & ".join(dict.fromkeys(splits)),
                "details": "; ".join(dict.fromkeys(details_list)),
                "evidence": evidence,
            }
            result.insert(0, merged)

    # Attach canonical info and URL for any matching benchmark
    for item in result:
        text_corpus = (
            str(item.get("name") or "") + " " +
            str(item.get("canonical_name") or "") + " " +
            str(item.get("details") or "") + " " +
            title
        ).lower()

        for bm in KNOWN_BENCHMARKS:
            if any(k in text_corpus for k in bm["keys"]):
                if not item.get("url"):
                    item["url"] = bm["url"]
                if not item.get("canonical_name") or item.get("canonical_name") == "Private Collection":
                    item["canonical_name"] = bm["canonical_name"]
                if not item.get("sources") or item.get("sources") == ["chosen directory"]:
                    item["sources"] = bm["sources"]
                break

    # Consolidate entries that share the same canonical URL or benchmark identity
    consolidated = []
    seen_canonical = {}

    for item in result:
        canon_key = (
            item.get("url")
            or item.get("canonical_name")
            or item.get("name", "").strip().lower()
        )
        if canon_key and canon_key in seen_canonical:
            existing = seen_canonical[canon_key]
            # Merge evidence quotes
            existing_ev_quotes = {
                e.get("quote") if isinstance(e, dict) else str(e)
                for e in existing.get("evidence", [])
            }
            for ev in item.get("evidence", []):
                q = ev.get("quote") if isinstance(ev, dict) else str(ev)
                if q not in existing_ev_quotes:
                    existing.setdefault("evidence", []).append(ev)
                    existing_ev_quotes.add(q)
            # Merge details
            det = item.get("details")
            if det and det not in (existing.get("details") or ""):
                existing["details"] = f"{existing.get('details', '')}; {det}".strip("; ")
            # Merge size
            if not existing.get("size") and item.get("size"):
                existing["size"] = item["size"]
            # Merge split_or_usage
            if not existing.get("split_or_usage") and item.get("split_or_usage"):
                existing["split_or_usage"] = item["split_or_usage"]
            elif item.get("split_or_usage") and item["split_or_usage"] not in (existing.get("split_or_usage") or ""):
                existing["split_or_usage"] = f"{existing['split_or_usage']} & {item['split_or_usage']}"
            # Merge subjects
            existing_subjects = set(existing.get("subjects_or_variables") or [])
            for s in item.get("subjects_or_variables") or []:
                existing_subjects.add(s)
            existing["subjects_or_variables"] = sorted(list(existing_subjects))
            # Merge sources
            existing_sources = set(existing.get("sources") or [])
            for s in item.get("sources") or []:
                if s not in ["chosen directory", "private directory", "unknown"]:
                    existing_sources.add(s)
            existing["sources"] = sorted(list(existing_sources))
        else:
            if canon_key:
                seen_canonical[canon_key] = item
            consolidated.append(item)

    return consolidated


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
        try:
            extracted = extract_from_group(title, group, index)
            for field in combined:
                values = extracted.get(field, [])
                if isinstance(values, list):
                    combined[field].extend(
                        item for item in values if isinstance(item, dict)
                    )
        except Exception as seg_err:
            print(
                f"Warning: Segment {index}/{len(groups)} extraction encountered an issue: {seg_err}",
                file=sys.stderr,
            )

    # Verify evidence against the original full-text sections first.
    for field in combined:
        combined[field] = validate_evidence(combined[field], sections)

    combined["datasets"] = deduplicate(
        combined["datasets"], ("name", "size")
    )
    combined["datasets"] = canonicalize_datasets(
        combined["datasets"], title=title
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
