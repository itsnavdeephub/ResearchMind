"""IEEE Official Template & Guideline Fetcher Adapter."""

from backend.manuscript.journal_retrieval.base_fetcher import BaseJournalFetcher


class IEEEFetcher(BaseJournalFetcher):
    """Retrieves official IEEE Author Center / IEEEtran templates and instructions."""

    publisher_id = "ieee"
    default_selectors = (
        "a[href*='IEEEtran']",
        "a[href*='template']",
        "a[href$='.docx']",
        "a[href$='.zip']",
        "a[href$='.tex']",
        "a[href$='.pdf']",
        "a[href]",
    )
