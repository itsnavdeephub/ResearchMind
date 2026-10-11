import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET


class ArxivClient:
    BASE_URL = "https://export.arxiv.org/api/query"

    NAMESPACE = {
        "atom": "http://www.w3.org/2005/Atom"
    }

    @staticmethod
    def _clean_text(element):
        if element is None or not element.text:
            return None

        return " ".join(element.text.split())

    def search(self, query: str, max_results: int = 10):
        query = " ".join(query.strip().split())

        if not query:
            return []

        # Search paper titles and abstracts, rather than every field.
        escaped_query = query.replace('"', '\\"')

        params = {
            "search_query": (
                f'ti:"{escaped_query}" OR '
                f'abs:"{escaped_query}"'
            ),
            "start": 0,
            "max_results": max_results,
            "sortBy": "relevance",
            "sortOrder": "descending",
        }

        url = (
            f"{self.BASE_URL}?"
            f"{urllib.parse.urlencode(params)}"
        )

        request = urllib.request.Request(
            url,
            headers={"User-Agent": "ResearchMind/1.0"},
        )

        with urllib.request.urlopen(
            request,
            timeout=30,
        ) as response:
            xml_data = response.read()

        root = ET.fromstring(xml_data)
        results = []

        for entry in root.findall("atom:entry", self.NAMESPACE):
            arxiv_url = self._clean_text(
                entry.find("atom:id", self.NAMESPACE)
            )

            title = self._clean_text(
                entry.find("atom:title", self.NAMESPACE)
            )

            abstract = self._clean_text(
                entry.find("atom:summary", self.NAMESPACE)
            )

            published = self._clean_text(
                entry.find("atom:published", self.NAMESPACE)
            )

            if not title or not arxiv_url:
                continue

            arxiv_id = (
                arxiv_url.rstrip("/").split("/")[-1]
            )

            # Remove version suffix from the identifier if present.
            import re
            arxiv_id = re.sub(r"v\d+$", "", arxiv_id)

            authors = []

            for author in entry.findall(
                "atom:author", self.NAMESPACE
            ):
                name = self._clean_text(
                    author.find("atom:name", self.NAMESPACE)
                )

                if name:
                    authors.append(name)

            results.append({
                "source": "arxiv",
                "arxiv_id": arxiv_id,
                "title": title,
                "abstract": abstract,
                "published": published,
                "authors": authors,
                "abs_url": (
                    f"https://arxiv.org/abs/{arxiv_id}"
                ),
                "pdf_url": (
                    f"https://arxiv.org/pdf/{arxiv_id}.pdf"
                ),
            })

        return results