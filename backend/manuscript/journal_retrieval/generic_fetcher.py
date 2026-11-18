"""Generic Official Journal Website Fetcher Adapter."""

from backend.manuscript.journal_retrieval.base_fetcher import BaseJournalFetcher


class GenericFetcher(BaseJournalFetcher):
    """Fallback adapter for independent or custom academic journals."""

    publisher_id = "generic"
    default_selectors = ("a[href]",)
