"""Elsevier Official Template & Guideline Fetcher Adapter."""

from backend.manuscript.journal_retrieval.base_fetcher import BaseJournalFetcher


class ElsevierFetcher(BaseJournalFetcher):
    """Retrieves official Elsevier Guide for Authors & elsarticle/CAS templates."""

    publisher_id = "elsevier"
    default_selectors = (
        "a[href*='elsarticle']",
        "a[href*='guide-for-authors']",
        "a[href*='latex']",
        "a[href$='.docx']",
        "a[href$='.zip']",
        "a[href$='.pdf']",
        "a[href]",
    )
