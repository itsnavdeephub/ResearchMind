"""Dataset Recommendation Engine for ResearchMind Manuscript Studio (Step 5).

Recommends datasets grounded in retrieved literature and researcher profile details,
strictly separating verified literature metadata from unverified AI suggestions,
and allowing researchers to accept/reject recommendations or add custom datasets.
"""

from __future__ import annotations

import uuid
from typing import Any


class DatasetRecommender:
    """Builds, normalizes, and manages verified vs. suggested dataset records."""

    @staticmethod
    def build_recommendations(
        manuscript: dict[str, Any],
        literature_papers: list[dict[str, Any]],
        llm_datasets: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        """Combine researcher-provided datasets, literature-extracted datasets, and LLM candidates safely."""
        recommendations: list[dict[str, Any]] = []
        seen_names: set[str] = set()

        # 1. Researcher-provided dataset info (if present in manuscript profile)
        dataset_info = str(manuscript.get("dataset_info") or "").strip()
        missing_dataset_info = not bool(dataset_info)
        if dataset_info:
            for raw_item in [x.strip() for x in dataset_info.replace(";", ",").split(",") if x.strip()]:
                low = raw_item.lower()
                if low in seen_names:
                    continue
                seen_names.add(low)
                recommendations.append({
                    "dataset_id": f"ds_{uuid.uuid4().hex[:8]}",
                    "dataset_name": raw_item,
                    "description": "Dataset explicitly specified by the researcher in the Manuscript Profile.",
                    "original_source": "Researcher Manuscript Profile",
                    "access_url": None,
                    "license": "Researcher-supplied (verify license documentation)",
                    "size_and_characteristics": "Specified by researcher — record exact split sizes before execution.",
                    "relevant_research_papers": [],
                    "advantages": ["Directly aligned with researcher's intended evaluation scope."],
                    "limitations": ["Exact license, URL, and split counts should be recorded explicitly for reproducibility."],
                    "suitability_explanation": "Primary dataset declared by the manuscript author.",
                    "source_origin": "researcher_provided",
                    "verified_metadata": True,
                    "selection_status": "accepted",
                    "selected_by_researcher": True,
                })

        # 2. Datasets observed directly in retrieved literature papers (Step 2/3 context)
        lit_dataset_map: dict[str, list[dict[str, Any]]] = {}
        for paper in literature_papers or []:
            p_title = paper.get("title") or "Indexed Paper"
            p_doi = paper.get("doi")
            p_ref = f"{p_title}{f' (DOI: {p_doi})' if p_doi else ''}"
            for ds_name in paper.get("datasets") or []:
                clean = str(ds_name).strip()
                if not clean:
                    continue
                lit_dataset_map.setdefault(clean.lower(), []).append({
                    "name": clean,
                    "paper_ref": p_ref,
                    "document_id": paper.get("document_id"),
                })

        for low_name, refs in lit_dataset_map.items():
            display_name = refs[0]["name"]
            if low_name in seen_names:
                # Attach literature provenance to existing researcher dataset
                for rec in recommendations:
                    if rec["dataset_name"].lower() == low_name:
                        rec["relevant_research_papers"] = [r["paper_ref"] for r in refs]
                continue
            seen_names.add(low_name)
            recommendations.append({
                "dataset_id": f"ds_{uuid.uuid4().hex[:8]}",
                "dataset_name": display_name,
                "description": f"Dataset referenced in {len(refs)} retrieved literature study/studies for this topic.",
                "original_source": "Retrieved Research Literature",
                "access_url": None,
                "license": "Not specified in retrieved passages — verify source license before use",
                "size_and_characteristics": "Exact size/split statistics not extracted from retrieved excerpts.",
                "relevant_research_papers": [r["paper_ref"] for r in refs],
                "advantages": ["Established benchmark appearing in retrieved domain literature."],
                "limitations": ["Access URL, full split counts, and licensing terms were not parsed from excerpts and require verification."],
                "suitability_explanation": f"Directly used in related prior work ({refs[0]['paper_ref']}).",
                "source_origin": "verified_literature",
                "verified_metadata": False,
                "selection_status": "recommended",
                "selected_by_researcher": False,
            })

        # 3. LLM-recommended candidate datasets — strictly marked as unverified AI suggestions unless backed by evidence
        for cand in llm_datasets or []:
            if not isinstance(cand, dict):
                continue
            name = str(cand.get("dataset_name") or "").strip()
            if not name or name.lower() in seen_names:
                continue
            seen_names.add(name.lower())

            matched_papers = cand.get("relevant_research_papers") or []
            if not isinstance(matched_papers, list):
                matched_papers = []
            verified_in_lit = name.lower() in lit_dataset_map

            # Strict anti-fabrication guard: never accept unverified invented URLs or licenses as verified facts
            raw_url = str(cand.get("access_url") or "").strip()
            raw_license = str(cand.get("license") or "").strip()
            recommendations.append({
                "dataset_id": f"ds_{uuid.uuid4().hex[:8]}",
                "dataset_name": name,
                "description": str(cand.get("description") or "AI-suggested candidate dataset relevant to problem scope.").strip(),
                "original_source": str(cand.get("original_source") or ("Retrieved Literature" if verified_in_lit else "AI Recommendation (Unverified)")).strip(),
                "access_url": raw_url if (verified_in_lit and raw_url.startswith(("http://", "https://"))) else None,
                "license": (
                    raw_license
                    if (verified_in_lit and raw_license and "unknown" not in raw_license.lower())
                    else "Unverified — researcher must verify dataset license and usage terms"
                ),
                "size_and_characteristics": str(
                    cand.get("size_and_characteristics") or "Unverified — confirm sample count, class balance, and splits from official source"
                ).strip(),
                "relevant_research_papers": matched_papers or ([r["paper_ref"] for r in lit_dataset_map.get(name.lower(), [])]),
                "advantages": cand.get("advantages") if isinstance(cand.get("advantages"), list) else [],
                "limitations": cand.get("limitations") if isinstance(cand.get("limitations"), list) else [
                    "Metadata (URL, license, sample statistics) must be verified by the researcher prior to execution."
                ],
                "suitability_explanation": str(cand.get("suitability_explanation") or "").strip(),
                "source_origin": "verified_literature" if verified_in_lit else "ai_recommendation_unverified",
                "verified_metadata": False,
                "selection_status": "recommended",
                "selected_by_researcher": False,
            })

        return {
            "missing_dataset_info": missing_dataset_info,
            "missing_dataset_warning": (
                "No dataset was specified in the Manuscript Profile; recommendations require researcher verification or custom dataset selection."
                if missing_dataset_info
                else None
            ),
            "recommendations": recommendations,
        }

    @staticmethod
    def add_custom_dataset(
        experiment: dict[str, Any],
        dataset_payload: dict[str, Any],
    ) -> dict[str, Any]:
        """Allow researcher to register/select their own dataset cleanly."""
        name = str(dataset_payload.get("dataset_name") or "").strip()
        if not name:
            raise ValueError("dataset_name is required.")

        record = {
            "dataset_id": f"ds_{uuid.uuid4().hex[:8]}",
            "dataset_name": name,
            "description": str(dataset_payload.get("description") or "Researcher-provided dataset.").strip(),
            "original_source": str(dataset_payload.get("original_source") or "Researcher Custom Entry").strip(),
            "access_url": str(dataset_payload.get("access_url") or "").strip() or None,
            "license": str(dataset_payload.get("license") or "Researcher-specified").strip(),
            "size_and_characteristics": str(dataset_payload.get("size_and_characteristics") or "Researcher-specified").strip(),
            "relevant_research_papers": dataset_payload.get("relevant_research_papers") or [],
            "advantages": dataset_payload.get("advantages") or ["Selected directly by researcher."],
            "limitations": dataset_payload.get("limitations") or [],
            "suitability_explanation": str(dataset_payload.get("suitability_explanation") or "Added by researcher.").strip(),
            "source_origin": "researcher_provided",
            "verified_metadata": True,
            "selection_status": "accepted",
            "selected_by_researcher": True,
        }
        experiment.setdefault("dataset_recommendations", []).append(record)
        selected = experiment.setdefault("selected_datasets", [])
        if name not in selected:
            selected.append(name)
        return record
