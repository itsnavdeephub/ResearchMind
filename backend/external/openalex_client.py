import re

import requests


class OpenAlexClient:

    BASE_URL = (
        "https://api.openalex.org/works"
    )

    def __init__(
        self,
        mailto: str | None = None
    ):

        self.mailto = mailto

    def search(
            self,
            query: str,
            per_page: int = 10
    ):
        params = {
            "search": query,
            "per-page": per_page,
            "sort": "publication_date:desc"
        }

        if self.mailto:
            params["mailto"] = self.mailto

        response = requests.get(
            self.BASE_URL,
            params=params,
            timeout=30
        )

        response.raise_for_status()

        data = response.json()

        return data.get(
            "results",
            []
        )

    @staticmethod
    def normalize(work: dict):

        ids = work.get("ids", {})

        primary_location = (
                work.get("primary_location")
                or {}
        )

        best_oa_location = (
                work.get("best_oa_location")
                or {}
        )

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
            for location in work.get("locations", []):
                candidate_pdf = location.get("pdf_url")
                if candidate_pdf:
                    pdf_url = candidate_pdf
                    break

        arxiv_id = ids.get("arxiv")

        if not arxiv_id:
            for url in (paper_url, pdf_url):
                if not url:
                    continue

                if "arxiv.org/" in url:
                    match = re.search(
                        r"arxiv\.org/(?:abs|pdf)/([^/?#]+)",
                        url,
                        re.IGNORECASE,
                    )

                    if match:
                        arxiv_id = match.group(1)
                        break

        source_url = (
            f"https://openalex.org/{openalex_id.rsplit('/', 1)[-1]}"
            if openalex_id
            else None
        )

        return {
            "source": "openalex",

            "source_url": source_url,

            "openalex_id": openalex_id,

            "doi": work.get("doi"),

            "title": work.get("title"),

            "publication_year": work.get(
                "publication_year"
            ),

            "publication_date": work.get(
                "publication_date"
            ),

            "type": work.get("type"),

            "authors": [
                author.get(
                    "author",
                    {}
                ).get("display_name")
                for author in work.get(
                    "authorships",
                    []
                )
            ],

            "is_open_access": (
                work.get(
                    "open_access",
                    {}
                ).get(
                    "is_oa",
                    False
                )
            ),

            "pdf_url": pdf_url,

            "paper_url": paper_url,

            "landing_page": paper_url,

            "arxiv_id": arxiv_id,
        }