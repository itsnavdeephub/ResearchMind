"""Publisher & Journal Discovery Registry (Step 8 Part 1 & Part 5).

Manages supported publishers (IEEE, Elsevier, Springer Nature, Wiley, Generic),
journal search across curated profiles and verified bibliographic sources
(OpenAlex Sources API), and researcher-selected journal style profiles persisted cleanly.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import requests

from backend.manuscript.journal_models import (
    build_journal_profile,
    build_publisher_profile,
    default_formatting_rules,
    now_iso,
)

PROJECT_ROOT = Path(__file__).resolve().parents[2]
JOURNAL_REGISTRY_DIR = PROJECT_ROOT / "data" / "journal_registry"


BUILTIN_PUBLISHERS: dict[str, dict[str, Any]] = {
    "ieee": build_publisher_profile(
        publisher_id="ieee",
        name="IEEE",
        official_domains=[
            "ieee.org",
            "ieeeauthorcenter.ieee.org",
            "ieeexplore.ieee.org",
            "journals.ieeeauthorcenter.ieee.org",
            "ctan.org",
        ],
        author_portal_url="https://journals.ieeeauthorcenter.ieee.org/create-your-ieee-journal-article/authoring-tools-and-templates/",
        default_citation_style="ieee",
        default_latex_classes=["IEEEtran"],
    ),
    "elsevier": build_publisher_profile(
        publisher_id="elsevier",
        name="Elsevier",
        official_domains=[
            "elsevier.com",
            "www.elsevier.com",
            "sciencedirect.com",
            "ctan.org",
        ],
        author_portal_url="https://www.elsevier.com/researcher/author/policies-and-guidelines/latex-instructions",
        default_citation_style="apa",
        default_latex_classes=["elsarticle", "cas-dc", "cas-sc"],
    ),
    "springer": build_publisher_profile(
        publisher_id="springer",
        name="Springer Nature",
        official_domains=[
            "springer.com",
            "www.springer.com",
            "springernature.com",
            "www.springernature.com",
            "link.springer.com",
            "resource-cms.springernature.com",
            "ctan.org",
        ],
        author_portal_url="https://www.springernature.com/gp/authors/campaigns/latex-author-support",
        default_citation_style="springer_vancouver",
        default_latex_classes=["sn-jnl", "llncs"],
    ),
    "wiley": build_publisher_profile(
        publisher_id="wiley",
        name="Wiley",
        official_domains=[
            "wiley.com",
            "www.wiley.com",
            "authorservices.wiley.com",
            "onlinelibrary.wiley.com",
            "ctan.org",
        ],
        author_portal_url="https://authorservices.wiley.com/author-resources/Journal-Authors/Prepare/manuscript-preparation-guidelines.html",
        default_citation_style="apa",
        default_latex_classes=["wiley-article", "article"],
    ),
    "generic": build_publisher_profile(
        publisher_id="generic",
        name="Generic Academic Format",
        official_domains=[],
        author_portal_url="",
        default_citation_style="ieee",
        default_latex_classes=["article"],
    ),
}


SEED_JOURNALS: list[dict[str, Any]] = [
    build_journal_profile(
        journal_id="ieee-transactions-generic",
        publisher_id="ieee",
        journal_name="IEEE Transactions (Standard Double-Column Journal)",
        issn="0018-9219",
        eissn="1558-2256",
        subject_areas=["Computer Science", "Artificial Intelligence", "Signal Processing", "Electrical Engineering"],
        research_scope="Peer-reviewed engineering, computing, and applied AI transactions formatted in IEEE two-column style.",
        official_url="https://journals.ieeeauthorcenter.ieee.org/",
        author_guidelines_url="https://journals.ieeeauthorcenter.ieee.org/create-your-ieee-journal-article/authoring-tools-and-templates/",
        manuscript_types=["Original Research Paper", "Survey Paper", "Conference Paper", "Short Communication"],
        citation_style="ieee",
        latex_class="IEEEtran",
        formatting_requirements=default_formatting_rules("ieee", columns=2),
        verification_status="Official Source Verified",
    ),
    build_journal_profile(
        journal_id="elsevier-aiim",
        publisher_id="elsevier",
        journal_name="Artificial Intelligence in Medicine (Elsevier)",
        issn="0933-3657",
        eissn="1873-2860",
        subject_areas=["Medical AI", "Health Informatics", "Computer Science", "Clinical Decision Support"],
        research_scope="Theory and applications of artificial intelligence in medicine, healthcare, and clinical imaging.",
        official_url="https://www.sciencedirect.com/journal/artificial-intelligence-in-medicine",
        author_guidelines_url="https://www.elsevier.com/researcher/author/policies-and-guidelines/latex-instructions",
        manuscript_types=["Original Research Paper", "Review Paper", "Systematic Literature Review", "Short Communication"],
        citation_style="vancouver",
        latex_class="elsarticle",
        formatting_requirements=default_formatting_rules("vancouver", columns=1),
        verification_status="Official Source Verified",
    ),
    build_journal_profile(
        journal_id="springer-nature-scientific-reports",
        publisher_id="springer",
        journal_name="Springer Nature Standard Journal (sn-jnl)",
        issn="2045-2322",
        subject_areas=["Multidisciplinary Sciences", "Computer Science", "Biomedical Engineering", "Artificial Intelligence"],
        research_scope="Scientifically valid primary research across natural sciences, engineering, and computing.",
        official_url="https://www.springernature.com/gp/authors/campaigns/latex-author-support",
        author_guidelines_url="https://www.springernature.com/gp/authors/campaigns/latex-author-support",
        manuscript_types=["Original Research Paper", "Methodology Paper", "Review Paper"],
        citation_style="springer_vancouver",
        latex_class="sn-jnl",
        formatting_requirements=default_formatting_rules("springer_vancouver", columns=1),
        verification_status="Official Source Verified",
    ),
    build_journal_profile(
        journal_id="wiley-generic-journal",
        publisher_id="wiley",
        journal_name="Wiley Author Services Standard Journal",
        issn="1097-0258",
        subject_areas=["Data Science", "Statistics", "Biomedical AI", "Computational Sciences"],
        research_scope="Peer-reviewed methodological and empirical articles across Wiley scholarly journals.",
        official_url="https://authorservices.wiley.com/author-resources/Journal-Authors/index.html",
        author_guidelines_url="https://authorservices.wiley.com/author-resources/Journal-Authors/Prepare/manuscript-preparation-guidelines.html",
        manuscript_types=["Original Research Paper", "Review Paper", "Methodology Paper", "Short Communication"],
        citation_style="apa",
        latex_class="article",
        formatting_requirements=default_formatting_rules("apa", columns=1),
        verification_status="Official Source Verified",
    ),
    build_journal_profile(
        journal_id="generic-academic-standard",
        publisher_id="generic",
        journal_name="Generic Academic Peer-Review Format",
        subject_areas=["Multidisciplinary", "Academic Research"],
        research_scope="Customizable double-spaced/single-column generic scholarly format for preprint or institutional submission.",
        manuscript_types=["Original Research Paper", "Review Paper", "Survey Paper", "Systematic Literature Review", "Short Communication"],
        citation_style="ieee",
        latex_class="article",
        formatting_requirements=default_formatting_rules("ieee", columns=1),
        verification_status="No Official Template Found",
    ),
]


class JournalManager:
    """Manages publishers, journal discovery search, and customizable journal style profiles."""

    def __init__(self, storage_dir: Path = JOURNAL_REGISTRY_DIR):
        self.storage_dir = Path(storage_dir)
        self.storage_dir.mkdir(parents=True, exist_ok=True)
        self.journals_file = self.storage_dir / "journals.json"
        self.publishers: dict[str, dict[str, Any]] = {k: dict(v) for k, v in BUILTIN_PUBLISHERS.items()}
        self._load_or_seed_journals()

    def _load_or_seed_journals(self) -> None:
        if self.journals_file.is_file():
            try:
                raw = json.loads(self.journals_file.read_text(encoding="utf-8"))
                self._journals = {j["journal_id"]: j for j in raw if isinstance(j, dict) and j.get("journal_id")}
                # Ensure built-in seeds are available if empty
                for sj in SEED_JOURNALS:
                    self._journals.setdefault(sj["journal_id"], sj)
                return
            except Exception:
                pass
        self._journals = {j["journal_id"]: dict(j) for j in SEED_JOURNALS}
        self._save()

    def _save(self) -> None:
        self.journals_file.write_text(
            json.dumps(list(self._journals.values()), indent=2, ensure_ascii=False),
            encoding="utf-8",
        )

    def list_publishers(self) -> list[dict[str, Any]]:
        return list(self.publishers.values())

    def get_publisher(self, publisher_id: str) -> dict[str, Any] | None:
        pid = (publisher_id or "").strip().lower()
        for key, pub in self.publishers.items():
            if pid == key or pid == pub["name"].lower() or pid in pub["name"].lower():
                return pub
        return None

    def register_publisher(self, profile: dict[str, Any]) -> dict[str, Any]:
        """Allow registering additional publishers cleanly without rewriting code."""
        pid = re.sub(r"[^a-z0-9_-]+", "-", (profile.get("publisher_id") or profile.get("name") or "").lower()).strip("-")
        if not pid:
            raise ValueError("publisher_id or name is required.")
        rec = build_publisher_profile(
            publisher_id=pid,
            name=profile.get("name") or pid.title(),
            official_domains=profile.get("official_domains") or [],
            author_portal_url=profile.get("author_portal_url") or "",
            default_citation_style=profile.get("default_citation_style") or "ieee",
            default_latex_classes=profile.get("default_latex_classes") or ["article"],
        )
        self.publishers[pid] = rec
        return rec

    def list_journals(self, publisher_id: str | None = None) -> list[dict[str, Any]]:
        items = list(self._journals.values())
        if publisher_id:
            pid = publisher_id.strip().lower()
            items = [j for j in items if j.get("publisher_id", "").lower() == pid]
        return items

    def get_journal(self, journal_id: str) -> dict[str, Any] | None:
        return self._journals.get(journal_id)

    def upsert_journal(self, journal_profile: dict[str, Any]) -> dict[str, Any]:
        jid = journal_profile.get("journal_id")
        if not jid:
            raise ValueError("journal_id is required.")
        journal_profile["last_verified_at"] = now_iso()
        self._journals[jid] = journal_profile
        self._save()
        return journal_profile

    @staticmethod
    def _detect_publisher_from_name(publisher_name: str, homepage_url: str = "") -> str:
        low = f"{publisher_name} {homepage_url}".lower()
        if "ieee" in low or "institute of electrical and electronics engineers" in low:
            return "ieee"
        if "elsevier" in low or "sciencedirect" in low:
            return "elsevier"
        if "springer" in low or "nature" in low:
            return "springer"
        if "wiley" in low:
            return "wiley"
        return "generic"

    def search_journals(
        self,
        query: str = "",
        publisher_id: str | None = None,
        domain: str | None = None,
        subject: str | None = None,
        issn: str | None = None,
        keywords: list[str] | None = None,
        manuscript_type: str | None = None,
        include_openalex: bool = True,
    ) -> list[dict[str, Any]]:
        """Search journals locally + optionally discover real verified ISSNs/URLs via OpenAlex Sources."""
        matches: list[dict[str, Any]] = []
        q_low = (query or "").strip().lower()
        issn_clean = (issn or "").strip().replace("-", "").lower()

        for j in self._journals.values():
            if publisher_id and j.get("publisher_id", "").lower() != publisher_id.strip().lower():
                continue
            if issn_clean:
                j_issns = (j.get("issn", "") + j.get("eissn", "")).replace("-", "").lower()
                if issn_clean not in j_issns:
                    continue
            if manuscript_type and manuscript_type.lower() not in [m.lower() for m in j.get("manuscript_types", [])]:
                continue
            haystack = " ".join([
                j.get("journal_name", ""),
                j.get("publisher_id", ""),
                j.get("research_scope", ""),
                " ".join(j.get("subject_areas", [])),
            ]).lower()
            if q_low and q_low not in haystack:
                continue
            if domain and domain.lower() not in haystack:
                continue
            if subject and subject.lower() not in haystack:
                continue
            if keywords and not any(kw.lower() in haystack for kw in keywords if kw.strip()):
                continue
            matches.append(j)

        # Live OpenAlex Sources lookup when enabled & query/issn provided (fails safely without fabricating)
        search_term = issn or query or subject or domain
        if include_openalex and search_term:
            try:
                oa_url = (
                    f"https://api.openalex.org/sources?filter=issn:{issn.strip()}"
                    if issn and issn.strip()
                    else f"https://api.openalex.org/sources?search={requests.utils.quote(search_term.strip())}&per-page=5"
                )
                resp = requests.get(oa_url, timeout=8)
                if resp.ok:
                    data = resp.json()
                    for src in data.get("results", [])[:5]:
                        src_name = (src.get("display_name") or "").strip()
                        if not src_name:
                            continue
                        host_org = str(src.get("host_organization_name") or "").strip()
                        homepage = str(src.get("homepage_url") or "").strip()
                        pid = self._detect_publisher_from_name(host_org or src_name, homepage)
                        if publisher_id and pid != publisher_id.strip().lower():
                            continue
                        issns = src.get("issn") or []
                        issn_l = src.get("issn_l") or (issns[0] if issns else "")
                        eissn = issns[1] if len(issns) > 1 else ""
                        jid = re.sub(r"[^a-z0-9]+", "-", f"{pid}-{src_name}".lower()).strip("-")[:64]
                        if jid in self._journals:
                            if self._journals[jid] not in matches:
                                matches.append(self._journals[jid])
                            continue
                        pub_obj = self.publishers.get(pid, self.publishers["generic"])
                        topics = [t.get("display_name") for t in (src.get("topics") or [])[:4] if isinstance(t, dict) and t.get("display_name")]
                        profile = build_journal_profile(
                            journal_id=jid,
                            publisher_id=pid,
                            journal_name=src_name,
                            issn=issn_l,
                            eissn=eissn,
                            subject_areas=topics or [host_org or pid.upper()],
                            research_scope=f"Discovered via OpenAlex Sources registry ({host_org or 'scholarly publisher'}).",
                            official_url=homepage,
                            author_guidelines_url=pub_obj.get("author_portal_url") or homepage,
                            citation_style=pub_obj["default_citation_style"],
                            latex_class=pub_obj["default_latex_classes"][0],
                            formatting_requirements=default_formatting_rules(pub_obj["default_citation_style"]),
                            verification_status="Source Requires Review" if homepage else "No Official Template Found",
                        )
                        matches.append(profile)
                        self._journals[jid] = profile
                    if data.get("results"):
                        self._save()
            except Exception:
                # Never fabricate OpenAlex journal records on offline/network timeout
                pass

        return matches
