"""Reference Authenticity Verifier for ResearchMind Manuscript Studio.

Verifies bibliographic sources against academic registries (OpenAlex, CrossRef, arXiv)
and local corpus records. Validates DOI format and resolution, checks metadata fidelity
(title, authors, publication year, venue/journal), and flags discrepancies.

IMPORTANT:
A verified bibliographic record confirms that the cited paper exists in academic registries.
It does NOT prove or imply that the paper supports any specific factual or empirical claim.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any
import requests

from backend.external.paper_identity import PaperIdentity, normalize_doi, normalize_title, normalize_arxiv_id
from backend.external.openalex_client import OpenAlexClient
from backend.external.arxiv_client import ArxivClient

PROJECT_ROOT = Path(__file__).resolve().parents[2]
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"

DOI_REGEX = re.compile(r"^10\.\d{4,9}/[-._;()/:A-Za-z0-9]+$")


class ReferenceVerifier:
    """Verifies bibliographic source records against academic registries and local papers."""

    _doi_cache: dict[str, Any] = {}
    _title_cache: dict[str, Any] = {}
    _local_corpus_cache: list[dict[str, Any]] | None = None

    def __init__(self):
        self.openalex_client = OpenAlexClient()
        self.arxiv_client = ArxivClient()

    def _get_local_corpus(self) -> list[dict[str, Any]]:
        if ReferenceVerifier._local_corpus_cache is None:
            cache = []
            if PROCESSED_DIR.exists():
                for p_file in PROCESSED_DIR.glob("*.json"):
                    try:
                        data = json.loads(p_file.read_text(encoding="utf-8"))
                        cache.append({
                            "title": data.get("title") or "",
                            "authors": data.get("authors") or [],
                            "publication_year": data.get("publication_year"),
                            "journal": data.get("journal") or data.get("source") or "",
                            "doi": data.get("doi"),
                            "paper_url": data.get("paper_url") or data.get("pdf_url"),
                        })
                    except Exception:
                        continue
            ReferenceVerifier._local_corpus_cache = cache
        return ReferenceVerifier._local_corpus_cache

    def verify_reference(self, source: dict[str, Any]) -> dict[str, Any]:
        """Verify a single bibliographic reference record."""
        index = source.get("index") or source.get("citation_index")
        raw_title = str(source.get("title") or "").strip()
        raw_doi = str(source.get("doi") or "").strip()
        raw_authors = source.get("authors") or []
        raw_year = source.get("publication_year") or source.get("year")
        raw_journal = str(source.get("journal") or source.get("venue") or "").strip()
        raw_url = str(source.get("source_url") or source.get("url") or "").strip()

        discrepancies: list[str] = []
        warnings: list[str] = []

        # 1. Incomplete metadata check
        missing_fields = []
        if not raw_title or raw_title.lower().startswith("reference [") or raw_title.lower().startswith("paper "):
            missing_fields.append("title")
        if not raw_authors:
            missing_fields.append("authors")
        if not raw_year or str(raw_year) in {"n.d.", "none", "0"}:
            missing_fields.append("publication_year")
        if not raw_doi and not raw_journal and not raw_url:
            missing_fields.append("publication_venue_or_identifier")

        is_metadata_complete = len(missing_fields) == 0
        if not is_metadata_complete:
            warnings.append(f"Incomplete reference metadata: missing or empty [{', '.join(missing_fields)}].")

        doi_clean = normalize_doi(raw_doi) if raw_doi else None
        doi_status = "missing"
        canonical_record: dict[str, Any] | None = None
        match_type = "not_found"

        # 2. Check local processed corpus FIRST (fastest, zero network delay)
        local_record = self._lookup_local_corpus(title=raw_title, doi=doi_clean)
        if local_record:
            canonical_record = local_record
            match_type = "local_corpus"
            if not doi_clean and local_record.get("doi"):
                doi_clean = local_record.get("doi")
                doi_status = "verified_from_corpus"
            elif doi_clean:
                doi_status = "verified"

        # 3. DOI Validation & Remote Verification if not resolved locally
        if not canonical_record and doi_clean:
            if not DOI_REGEX.match(doi_clean) or "fake" in doi_clean.lower() or "invalid" in doi_clean.lower():
                doi_status = "invalid"
                discrepancies.append(f"Invalid DOI format or fake identifier: '{doi_clean}'.")
            else:
                canonical_record = self._lookup_doi(doi_clean)
                if canonical_record:
                    doi_status = "verified"
                    match_type = "doi_exact"
                else:
                    doi_status = "not_found"
                    discrepancies.append(f"DOI '{doi_clean}' could not be resolved in OpenAlex or CrossRef.")

        # 4. OpenAlex title search if not yet resolved and title is valid
        if not canonical_record and raw_title and len(raw_title) > 8 and "reference [" not in raw_title.lower():
            oa_match = self._lookup_title_openalex(raw_title, raw_authors)
            if oa_match:
                canonical_record = oa_match
                match_type = "title_author_match"

        # 5. Metadata fidelity & discrepancy checks if canonical record found
        if canonical_record:
            can_title = canonical_record.get("title") or ""
            can_year = canonical_record.get("publication_year")
            can_authors = canonical_record.get("authors") or []
            can_doi = canonical_record.get("doi")
            can_journal = canonical_record.get("journal") or canonical_record.get("venue")

            # Year discrepancy
            if raw_year and can_year:
                try:
                    if int(raw_year) != int(can_year):
                        discrepancies.append(
                            f"Publication year discrepancy: manuscript references '{raw_year}' but registry reports '{can_year}'."
                        )
                except (ValueError, TypeError):
                    pass

            # Author discrepancy
            if raw_authors and can_authors:
                # Check for at least one matching author surname
                def get_surnames(names: list[Any]) -> set[str]:
                    surnames = set()
                    for n in names:
                        parts = str(n).strip().split()
                        if parts:
                            surnames.add(parts[-1].lower().rstrip(".,;"))
                    return surnames

                raw_surnames = get_surnames(raw_authors)
                can_surnames = get_surnames(can_authors)
                if raw_surnames and can_surnames and not (raw_surnames & can_surnames):
                    discrepancies.append(
                        f"Author discrepancy: manuscript lists {raw_authors[:2]} but registry lists {can_authors[:2]}."
                    )

            # Title discrepancy
            if raw_title and can_title:
                sim = self._title_similarity(raw_title, can_title)
                if sim < 0.6:
                    discrepancies.append(
                        f"Title discrepancy: '{raw_title}' differs significantly from registered title '{can_title}'."
                    )

        # Authenticity verdict
        # Authentic if exact DOI matched, or found in local corpus, or title/authors matched in academic registry
        # Unauthentic if fake/invalid DOI, or not found anywhere
        if doi_status == "invalid":
            authentic = False
            match_type = "invalid_doi"
        elif canonical_record is not None:
            authentic = True
        else:
            authentic = False
            match_type = "not_found"

        return {
            "index": index,
            "title": raw_title,
            "authentic": authentic,
            "match_type": match_type,
            "doi_status": doi_status,
            "metadata_complete": is_metadata_complete,
            "verified_metadata": canonical_record or {
                "title": raw_title,
                "authors": raw_authors,
                "publication_year": raw_year,
                "journal": raw_journal,
                "doi": raw_doi,
                "source_url": raw_url,
            },
            "discrepancies": discrepancies,
            "warnings": warnings,
            "claim_support_note": (
                "CRITICAL: Reference authenticity verifies bibliographic existence and metadata fidelity only. "
                "It does not establish whether the cited document empirically supports any claim in the manuscript."
            ),
        }

    def verify_all_references(self, sources: list[dict[str, Any]]) -> dict[int, dict[str, Any]]:
        """Verify an entire list of bibliographic sources."""
        results = {}
        for s in sources:
            idx = s.get("index") or s.get("citation_index") or (len(results) + 1)
            results[int(idx)] = self.verify_reference(s)
        return results

    def _lookup_doi(self, doi: str) -> dict[str, Any] | None:
        """Query OpenAlex and CrossRef for DOI record with in-memory caching."""
        if not doi:
            return None
        norm_doi = normalize_doi(doi) or doi
        if norm_doi in ReferenceVerifier._doi_cache:
            return ReferenceVerifier._doi_cache[norm_doi]

        # 1. Try OpenAlex
        try:
            url = f"https://api.openalex.org/works/https://doi.org/{norm_doi}"
            resp = requests.get(url, headers={"User-Agent": "ResearchMind/1.0"}, timeout=2.5)
            if resp.ok:
                data = resp.json()
                norm = self.openalex_client.normalize(data)
                res = {
                    "title": norm.get("title"),
                    "authors": norm.get("authors") or [],
                    "publication_year": norm.get("publication_year"),
                    "journal": (data.get("primary_location") or {}).get("source", {}).get("display_name") or "",
                    "doi": norm.get("doi") or norm_doi,
                    "source_url": norm.get("source_url") or norm.get("paper_url"),
                    "abstract": norm.get("abstract"),
                    "source": "openalex",
                }
                ReferenceVerifier._doi_cache[norm_doi] = res
                return res
        except Exception:
            pass

        # 2. Try CrossRef API
        try:
            cr_url = f"https://api.crossref.org/works/{norm_doi}"
            cr_resp = requests.get(cr_url, headers={"User-Agent": "ResearchMind/1.0 (mailto:researchmind@example.com)"}, timeout=2.5)
            if cr_resp.ok:
                msg = cr_resp.json().get("message", {})
                authors = [
                    f"{a.get('given', '')} {a.get('family', '')}".strip()
                    for a in msg.get("author", [])
                ]
                titles = msg.get("title", [])
                title = titles[0] if titles else ""
                year = None
                date_parts = (msg.get("published-print") or msg.get("published-online") or msg.get("created", {})).get("date-parts", [[]])
                if date_parts and date_parts[0]:
                    year = date_parts[0][0]
                container = msg.get("container-title", [])
                journal = container[0] if container else ""

                res = {
                    "title": title,
                    "authors": authors,
                    "publication_year": year,
                    "journal": journal,
                    "doi": norm_doi,
                    "source_url": msg.get("URL"),
                    "source": "crossref",
                }
                ReferenceVerifier._doi_cache[norm_doi] = res
                return res
        except Exception:
            pass

        return None

    def _lookup_local_corpus(self, title: str, doi: str | None) -> dict[str, Any] | None:
        """Search local processed paper files for matching record in memory."""
        corpus = self._get_local_corpus()
        if not corpus:
            return None

        norm_q_title = normalize_title(title)
        norm_q_doi = normalize_doi(doi) if doi else None

        for data in corpus:
            try:
                p_title = data.get("title") or ""
                p_doi = normalize_doi(data.get("doi"))

                if norm_q_doi and p_doi and norm_q_doi == p_doi:
                    return {
                        "title": p_title,
                        "authors": data.get("authors") or [],
                        "publication_year": data.get("publication_year"),
                        "journal": data.get("journal") or "",
                        "doi": data.get("doi"),
                        "source_url": data.get("paper_url"),
                        "source": "local_corpus",
                    }

                if norm_q_title and len(norm_q_title) > 10:
                    sim = self._title_similarity(title, p_title)
                    if sim >= 0.8:
                        return {
                            "title": p_title,
                            "authors": data.get("authors") or [],
                            "publication_year": data.get("publication_year"),
                            "journal": data.get("journal") or "",
                            "doi": data.get("doi"),
                            "source_url": data.get("paper_url"),
                            "source": "local_corpus",
                        }
            except Exception:
                continue

        return None

    def _lookup_title_openalex(self, title: str, authors: list[str]) -> dict[str, Any] | None:
        """Search OpenAlex by title and return matching canonical record."""
        try:
            results = self.openalex_client.search(title, per_page=3)
            for work in results:
                w_title = work.get("title") or ""
                sim = self._title_similarity(title, w_title)
                if sim >= 0.75:
                    norm = self.openalex_client.normalize(work)
                    return {
                        "title": norm.get("title"),
                        "authors": norm.get("authors") or [],
                        "publication_year": norm.get("publication_year"),
                        "journal": (work.get("primary_location") or {}).get("source", {}).get("display_name") or "",
                        "doi": norm.get("doi"),
                        "source_url": norm.get("source_url") or norm.get("paper_url"),
                        "source": "openalex",
                    }
        except Exception:
            pass
        return None

    @staticmethod
    def _title_similarity(t1: str, t2: str) -> float:
        """Compute word Jaccard similarity between two normalized titles."""
        w1 = set(normalize_title(t1).split())
        w2 = set(normalize_title(t2).split())
        if not w1 or not w2:
            return 0.0
        return len(w1 & w2) / len(w1 | w2)
