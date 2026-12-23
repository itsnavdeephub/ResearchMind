
import re

import requests


class OpenAlexClient:
    BASE_URL = "https://api.openalex.org/works"

    def __init__(self, mailto: str | None = None):
        self.mailto = mailto

    def search(self, query: str, per_page: int = 10):
        params = {
            "search": query,
            "per-page": per_page,
        }

        if self.mailto:
            params["mailto"] = self.mailto

        response = requests.get(
            self.BASE_URL,
            params=params,
            timeout=30,
        )
        response.raise_for_status()

        data = response.json()
        return data.get("results", [])

    @staticmethod
    def reconstruct_abstract(work: dict) -> str | None:
        """Reconstruct an abstract from OpenAlex's inverted index."""
        inverted = work.get("abstract_inverted_index")

        if not inverted:
            return None

        words = []

        for word, positions in inverted.items():
            for position in positions:
                words.append((position, word))

        words.sort(key=lambda item: item[0])

        return " ".join(word for _, word in words)

    @staticmethod
    def normalize(work: dict):
        ids = work.get("ids") or {}

        primary_location = work.get("primary_location") or {}
        best_oa_location = work.get("best_oa_location") or {}

        openalex_id = work.get("id")

        paper_url = (
            best_oa_location.get("landing_page_url")
            or primary_location.get("landing_page_url")
        )

        pdf_url = (
            best_oa_location.get("pdf_url")
            or primary_location.get("pdf_url")
        )

        if not pdf_url:
            for location in work.get("locations") or []:
                candidate_pdf = location.get("pdf_url")
                if candidate_pdf:
                    pdf_url = candidate_pdf
                    break

        arxiv_id = ids.get("arxiv")

        if not arxiv_id:
            for url in (paper_url, pdf_url):
                if not url or "arxiv.org/" not in url.lower():
                    continue

                match = re.search(
                    r"arxiv\.org/(?:abs|pdf)/([^/?#]+)",
                    url,
                    re.IGNORECASE,
                )

                if match:
                    arxiv_id = match.group(1).removesuffix(".pdf")
                    break

        source_url = (
            f"https://openalex.org/{openalex_id.rsplit('/', 1)[-1]}"
            if openalex_id
            else None
        )

        authors = [
            (author.get("author") or {}).get("display_name")
            for author in work.get("authorships", [])
            if (author.get("author") or {}).get("display_name")
        ]

        open_access = work.get("open_access") or {}

        return {
            "source": "openalex",
            "source_url": source_url,
            "openalex_id": openalex_id,
            "doi": work.get("doi"),
            "title": work.get("title"),
            "abstract": OpenAlexClient.reconstruct_abstract(work),
            "publication_year": work.get("publication_year"),
            "publication_date": work.get("publication_date"),
            "type": work.get("type"),
            "authors": authors,
            "is_open_access": open_access.get("is_oa", False),
            "pdf_url": pdf_url,
            "paper_url": paper_url,
            "landing_page": paper_url,
            "arxiv_id": arxiv_id,
        }
