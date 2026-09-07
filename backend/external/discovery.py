from backend.external.openalex_client import (
    OpenAlexClient
)


class PaperDiscovery:

    def __init__(self):

        self.openalex = OpenAlexClient()

    def generate_queries(
        self,
        query: str
    ):

        query = query.strip()

        queries = []

        # Original query
        queries.append(query)

        words = query.split()

        # Last important concept
        if len(words) >= 2:

            queries.append(
                " ".join(words[-3:])
            )

        # Remove common research words
        stop_words = {
            "classification",
            "study",
            "research",
            "model",
            "models",
            "based",
            "using",
            "approach",
            "approaches"
        }

        important_words = [
            word
            for word in words
            if word.lower()
            not in stop_words
        ]

        if important_words:

            queries.append(
                " ".join(
                    important_words
                )
            )

        # Keep unique queries
        unique_queries = []

        for q in queries:

            q = q.strip()

            if q and q not in unique_queries:

                unique_queries.append(q)

        return unique_queries

    def search(
        self,
        query: str,
        per_query: int = 10
    ):

        queries = self.generate_queries(
            query
        )

        print(
            "\nGenerated search queries:"
        )

        for q in queries:

            print(
                "  →",
                q
            )

        all_results = {}

        for q in queries:

            print(
                f"\nSearching OpenAlex: {q}"
            )

            results = self.openalex.search(
                query=q,
                per_page=per_query
            )

            print(
                f"Found: {len(results)}"
            )

            for work in results:

                normalized = (
                    self.openalex.normalize(
                        work
                    )
                )

                # Prefer DOI as identity
                identity = (
                    normalized.get("doi")
                    or
                    normalized.get(
                        "openalex_id"
                    )
                    or
                    normalized.get(
                        "title"
                    )
                )

                if identity:

                    all_results[
                        identity.lower()
                    ] = normalized

        return list(
            all_results.values()
        )