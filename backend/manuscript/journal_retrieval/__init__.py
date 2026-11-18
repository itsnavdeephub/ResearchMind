"""Journal Template Retrieval Package & Unified Coordinator (Step 8 Part 1)."""

from __future__ import annotations

from typing import Any

from backend.manuscript.journal_registry import JournalManager
from backend.manuscript.journal_retrieval.base_fetcher import BaseJournalFetcher
from backend.manuscript.journal_retrieval.elsevier_fetcher import ElsevierFetcher
from backend.manuscript.journal_retrieval.generic_fetcher import GenericFetcher
from backend.manuscript.journal_retrieval.ieee_fetcher import IEEEFetcher
from backend.manuscript.journal_retrieval.springer_fetcher import SpringerFetcher
from backend.manuscript.journal_retrieval.template_downloader import SafeTemplateDownloader
from backend.manuscript.journal_retrieval.wiley_fetcher import WileyFetcher
from backend.manuscript.template_library import TemplateLibrary


class JournalTemplateFetcher:
    """Routes template and guideline retrieval jobs to publisher-specific adapters."""

    def __init__(
        self,
        journal_manager: JournalManager | None = None,
        downloader: SafeTemplateDownloader | None = None,
        library: TemplateLibrary | None = None,
    ):
        self.journal_manager = journal_manager or JournalManager()
        self.downloader = downloader or SafeTemplateDownloader()
        self.library = library or TemplateLibrary()
        self.jobs_by_journal: dict[str, dict[str, Any]] = {}

        self.adapters: dict[str, type[BaseJournalFetcher]] = {
            "ieee": IEEEFetcher,
            "elsevier": ElsevierFetcher,
            "springer": SpringerFetcher,
            "wiley": WileyFetcher,
            "generic": GenericFetcher,
        }

    def register_adapter(self, publisher_id: str, adapter_cls: type[BaseJournalFetcher]) -> None:
        self.adapters[publisher_id.lower()] = adapter_cls

    def get_adapter(self, publisher_id: str) -> BaseJournalFetcher:
        cls = self.adapters.get((publisher_id or "generic").lower(), GenericFetcher)
        return cls(downloader=self.downloader, library=self.library)

    def retrieve(self, journal_id: str, retrieve_templates: bool = True) -> dict[str, Any]:
        journal = self.journal_manager.get_journal(journal_id)
        if not journal:
            raise ValueError(f"Journal '{journal_id}' not found.")
        adapter = self.get_adapter(journal.get("publisher_id", "generic"))
        job = adapter.retrieve_for_journal(journal, self.journal_manager, retrieve_templates=retrieve_templates)
        self.jobs_by_journal[journal_id] = job
        return job

    def get_retrieval_status(self, journal_id: str) -> dict[str, Any] | None:
        return self.jobs_by_journal.get(journal_id)


__all__ = [
    "BaseJournalFetcher",
    "IEEEFetcher",
    "ElsevierFetcher",
    "SpringerFetcher",
    "WileyFetcher",
    "GenericFetcher",
    "JournalTemplateFetcher",
]
