"""Wiley Author Services Official Template & Guideline Fetcher Adapter."""

from backend.manuscript.journal_retrieval.base_fetcher import BaseJournalFetcher


class WileyFetcher(BaseJournalFetcher):
    """Retrieves official Wiley Author Services manuscript preparation guidelines & templates."""

    publisher_id = "wiley"
    default_selectors = (
        "a[href*='wiley']",
        "a[href*='manuscript-preparation']",
        "a[href$='.docx']",
        "a[href$='.zip']",
        "a[href$='.pdf']",
        "a[href]",
    )
