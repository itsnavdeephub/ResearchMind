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
    def normalize(
        work: dict
    ):

        ids = work.get(
            "ids",
            {}
        )

        primary_location = (
            work.get(
                "primary_location"
            )
            or {}
        )

        best_oa_location = (
            work.get(
                "best_oa_location"
            )
            or {}
        )

        return {

            "source":
                "openalex",

            "openalex_id":
                work.get(
                    "id"
                ),

            "doi":
                work.get(
                    "doi"
                ),

            "title":
                work.get(
                    "title"
                ),

            "publication_year":
                work.get(
                    "publication_year"
                ),

            "publication_date":
                work.get(
                    "publication_date"
                ),

            "type":
                work.get(
                    "type"
                ),

            "authors": [

                author.get(
                    "author",
                    {}
                ).get(
                    "display_name"
                )

                for author in
                work.get(
                    "authorships",
                    []
                )

            ],

            "is_open_access":
                (
                    work.get(
                        "open_access",
                        {}
                    ).get(
                        "is_oa",
                        False
                    )
                ),

            "pdf_url":
                (
                    best_oa_location
                    .get(
                        "pdf_url"
                    )
                    or
                    primary_location
                    .get(
                        "pdf_url"
                    )
                ),

            "landing_page":
                (
                    best_oa_location
                    .get(
                        "landing_page_url"
                    )
                    or
                    primary_location
                    .get(
                        "landing_page_url"
                    )
                ),

            "arxiv_id":
                ids.get(
                    "arxiv"
                )
        }