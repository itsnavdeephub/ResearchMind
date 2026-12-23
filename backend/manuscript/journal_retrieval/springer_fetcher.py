"""Springer Nature Official Template & Guideline Fetcher Adapter."""

from backend.manuscript.journal_retrieval.base_fetcher import BaseJournalFetcher


class SpringerFetcher(BaseJournalFetcher):
    """Retrieves official Springer Nature (sn-jnl / LLNCS) templates and submission guides."""

    publisher_id = "springer"
    default_selectors = (
        "a[href*='sn-jnl']",
        "a[href*='llncs']",
        "a[href*='resource-cms']",
        "a[href$='.docx']",
        "a[href$='.zip']",
        "a[href$='.pdf']",
        "a[href]",
    )
