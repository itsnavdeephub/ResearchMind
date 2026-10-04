import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET


class ArxivClient:

    BASE_URL = (
        "https://export.arxiv.org/api/query"
    )

    NAMESPACE = {
        "atom":
        "http://www.w3.org/2005/Atom"
    }

    def search(
        self,
        query: str,
        max_results: int = 10
    ):

        params = {

            "search_query":
                f"all:{query}",

            "start":
                0,

            "max_results":
                max_results,

            "sortBy":
                "submittedDate",

            "sortOrder":
                "descending"
        }

        url = (
            self.BASE_URL
            + "?"
            + urllib.parse.urlencode(
                params
            )
        )

        with urllib.request.urlopen(
            url,
            timeout=30
        ) as response:

            xml_data = (
                response.read()
            )

        root = ET.fromstring(
            xml_data
        )

        results = []

        for entry in root.findall(
            "atom:entry",
            self.NAMESPACE
        ):

            entry_id = entry.find(
                "atom:id",
                self.NAMESPACE
            )

            title = entry.find(
                "atom:title",
                self.NAMESPACE
            )

            summary = entry.find(
                "atom:summary",
                self.NAMESPACE
            )

            published = entry.find(
                "atom:published",
                self.NAMESPACE
            )

            authors = []

            for author in entry.findall(
                "atom:author",
                self.NAMESPACE
            ):

                name = author.find(
                    "atom:name",
                    self.NAMESPACE
                )

                if name is not None:

                    authors.append(
                        name.text.strip()
                    )

            arxiv_url = (
                entry_id.text.strip()
                if entry_id is not None
                else None
            )

            arxiv_id = (
                arxiv_url
                .rstrip("/")
                .split("/")
                [-1]
                if arxiv_url
                else None
            )

            results.append({

                "source":
                    "arxiv",

                "arxiv_id":
                    arxiv_id,

                "title":
                    (
                        title.text.strip()
                        if title is not None
                        else None
                    ),

                "abstract":
                    (
                        summary.text.strip()
                        if summary is not None
                        else None
                    ),

                "published":
                    (
                        published.text
                        if published is not None
                        else None
                    ),

                "authors":
                    authors,

                "abs_url":
                    arxiv_url,

                "pdf_url":
                    (
                        f"https://arxiv.org/pdf/"
                        f"{arxiv_id}.pdf"
                        if arxiv_id
                        else None
                    )
            })

        return results