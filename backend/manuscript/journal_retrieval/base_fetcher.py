"""Base & Publisher-Specific Official Journal Template Fetchers (Step 8 Part 1)."""

from __future__ import annotations

import uuid
from typing import Any
from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup

from backend.manuscript.journal_models import now_iso
from backend.manuscript.journal_registry import JournalManager
from backend.manuscript.journal_retrieval.guideline_extractor import GuidelineExtractor
from backend.manuscript.journal_retrieval.source_validator import check_robots_txt_allowed
from backend.manuscript.journal_retrieval.template_downloader import SafeTemplateDownloader
from backend.manuscript.template_library import TemplateLibrary


class BaseJournalFetcher:
    """Common retrieval adapter workflow across publisher portals & journal homepages."""

    publisher_id: str = "generic"
    default_selectors: tuple[str, ...] = ("a[href]",)

    def __init__(
        self,
        downloader: SafeTemplateDownloader | None = None,
        library: TemplateLibrary | None = None,
    ):
        self.downloader = downloader or SafeTemplateDownloader()
        self.library = library or TemplateLibrary()

    def discover_links(self, html: str, base_url: str) -> dict[str, list[str]]:
        """Extract candidate guideline pages and template downloads from an HTML page robustly."""
        soup = BeautifulSoup(html or "", "html.parser")
        guideline_links: list[str] = []
        docx_links: list[str] = []
        latex_links: list[str] = []
        pdf_links: list[str] = []
        repo_links: list[str] = []

        for sel in self.default_selectors:
            for a in soup.select(sel):
                href = (a.get("href") or "").strip()
                if not href or href.startswith(("#", "mailto:", "javascript:")):
                    continue
                abs_url = urljoin(base_url, href)
                low_url = abs_url.lower()
                link_txt = (a.get_text(" ", strip=True) or "").lower()

                if low_url.endswith((".docx", ".doc")) or ("word" in link_txt and "template" in link_txt):
                    if abs_url not in docx_links:
                        docx_links.append(abs_url)
                elif any(low_url.endswith(ext) for ext in (".tex", ".cls", ".zip")) and (
                    "latex" in link_txt or "template" in link_txt or "tex" in low_url or "cls" in low_url
                ):
                    if abs_url not in latex_links:
                        latex_links.append(abs_url)
                elif low_url.endswith(".pdf") and any(w in link_txt + low_url for w in ("guide", "instruction", "author", "format", "manuscript")):
                    if abs_url not in pdf_links:
                        pdf_links.append(abs_url)
                elif any(dom in low_url for dom in ("overleaf.com", "github.com", "ctan.org")) and any(w in link_txt + low_url for w in ("template", "latex", "tex")):
                    if abs_url not in repo_links:
                        repo_links.append(abs_url)
                elif any(w in link_txt + low_url for w in ("author", "guideline", "instruction", "template", "prepare", "submission")):
                    if abs_url not in guideline_links and abs_url != base_url:
                        guideline_links.append(abs_url)

        return {
            "guideline_links": guideline_links[:8],
            "docx_links": docx_links[:4],
            "latex_links": latex_links[:4],
            "pdf_links": pdf_links[:4],
            "repo_links": repo_links[:4],
        }

    def retrieve_for_journal(
        self,
        journal: dict[str, Any],
        journal_manager: JournalManager,
        retrieve_templates: bool = True,
    ) -> dict[str, Any]:
        """Run end-to-end discovery, official source validation, guideline extraction, and template download."""
        job_id = f"job_{uuid.uuid4().hex[:8]}"
        started_at = now_iso()
        logs: list[str] = []
        journal_id = journal["journal_id"]
        official_url = journal.get("official_url") or ""
        guidelines_url = journal.get("author_guidelines_url") or official_url

        if not guidelines_url:
            return {
                "job_id": job_id,
                "journal_id": journal_id,
                "publisher_id": self.publisher_id,
                "retrieval_status": "No Official Template Found",
                "verification_status": "No Official Template Found",
                "message": "Journal profile lacks an official website or author guidelines URL.",
                "templates": [],
                "extracted_guidelines": None,
                "logs": ["No official URL configured for this journal."],
                "started_at": started_at,
                "completed_at": now_iso(),
            }

        # Check robots.txt politely (never breaks offline if no robots.txt route exists)
        if not check_robots_txt_allowed(guidelines_url):
            return {
                "job_id": job_id,
                "journal_id": journal_id,
                "publisher_id": self.publisher_id,
                "retrieval_status": "Source Requires Review",
                "verification_status": "Source Requires Review",
                "message": "Disallowed by target site robots.txt.",
                "templates": [],
                "extracted_guidelines": None,
                "logs": ["Respecting robots.txt disallow directive."],
                "started_at": started_at,
                "completed_at": now_iso(),
            }

        page_res = self.downloader.fetch_url_safely(
            guidelines_url,
            publisher_id=self.publisher_id,
            official_journal_url=official_url,
            expected_binary=False,
        )
        if not page_res["ok"]:
            journal["verification_status"] = page_res["status"]
            journal_manager.upsert_journal(journal)
            return {
                "job_id": job_id,
                "journal_id": journal_id,
                "publisher_id": self.publisher_id,
                "retrieval_status": page_res["status"],
                "verification_status": page_res["status"],
                "message": page_res["reason"],
                "templates": [],
                "extracted_guidelines": None,
                "logs": [page_res["reason"]],
                "started_at": started_at,
                "completed_at": now_iso(),
            }

        html_text = page_res["content_bytes"].decode("utf-8", errors="ignore")
        logs.append(f"Fetched official guidelines HTML ({len(html_text)} chars) from {page_res['source_url']}.")
        html_extracted = GuidelineExtractor.extract_from_html(
            html_text,
            source_url=page_res["source_url"],
            base_rules=journal.get("formatting_requirements"),
        )

        discovered = self.discover_links(html_text, page_res["source_url"])
        saved_templates: list[dict[str, Any]] = []
        merged_rules = html_extracted["formatting_requirements"]
        all_provenance = list(html_extracted["provenance"])

        if retrieve_templates:
            candidate_downloads = (
                discovered["docx_links"][:2]
                + discovered["latex_links"][:2]
                + discovered["pdf_links"][:2]
            )
            for dl_url in candidate_downloads:
                dl_res = self.downloader.fetch_url_safely(
                    dl_url,
                    publisher_id=self.publisher_id,
                    official_journal_url=official_url,
                    linked_from_official_page=True,
                    expected_binary=True,
                )
                if not dl_res["ok"]:
                    logs.append(f"Skipped template link {dl_url}: {dl_res['reason']}")
                    continue
                try:
                    trec = self.library.save_template_bytes(
                        publisher_id=self.publisher_id,
                        journal_id=journal_id,
                        filename=dl_res["filename"],
                        raw_bytes=dl_res["content_bytes"],
                        source_type="official_retrieved",
                        verification_status=dl_res["status"],
                        source_url=dl_res["source_url"],
                        mime_type=dl_res["mime_type"],
                    )
                    saved_templates.append(trec)
                    ext_prov = (trec.get("extracted_guidelines") or {}).get("provenance") or []
                    all_provenance.extend(ext_prov)
                    if trec["template_id"] not in journal.get("template_ids", []):
                        journal.setdefault("template_ids", []).append(trec["template_id"])
                    logs.append(f"Saved official {trec['template_format']} template '{trec['original_filename']}' (sha256: {trec['checksum_sha256'][:12]}...).")
                except Exception as exc:
                    logs.append(f"Failed storing {dl_url}: {exc}")

        if saved_templates:
            verif_status = saved_templates[0]["verification_status"]
            ret_status = verif_status
        else:
            # Guidelines-only journal without downloadable templates
            verif_status = "No Official Template Found" if retrieve_templates else page_res["status"]
            ret_status = verif_status
            logs.append("No downloadable DOCX/LaTeX template files discovered; constructed configurable profile from retrieved guidelines.")

        journal["formatting_requirements"] = merged_rules
        journal["extracted_rule_provenance"] = all_provenance
        journal["verification_status"] = verif_status
        journal["available_repositories"] = discovered["repo_links"]
        journal_manager.upsert_journal(journal)

        return {
            "job_id": job_id,
            "journal_id": journal_id,
            "publisher_id": self.publisher_id,
            "source_url": page_res["source_url"],
            "retrieval_status": ret_status,
            "verification_status": verif_status,
            "message": logs[-1] if logs else "Retrieval finished.",
            "discovered_links": discovered,
            "templates": saved_templates,
            "extracted_guidelines": {
                "formatting_requirements": merged_rules,
                "provenance": all_provenance,
            },
            "logs": logs,
            "started_at": started_at,
            "completed_at": now_iso(),
        }
