import re


class PaperIdentity:

    @staticmethod
    def normalize_doi(doi):

        if not doi:
            return None

        doi = doi.strip().lower()

        doi = doi.replace(
            "https://doi.org/",
            ""
        )

        doi = doi.replace(
            "https://doi.org/",
            ""
        )

        doi = doi.replace(
            "doi:",
            ""
        )

        return doi.strip().rstrip(".,;")

    @staticmethod
    def normalize_arxiv_id(arxiv_id):

        if not arxiv_id:
            return None

        arxiv_id = arxiv_id.strip()

        arxiv_id = re.sub(
            r"^https?://arxiv.org/(abs|pdf)/",
            "",
            arxiv_id
        )

        arxiv_id = arxiv_id.replace(
            ".pdf",
            ""
        )

        return arxiv_id

    @staticmethod
    def normalize_title(title):

        if not title:
            return ""

        title = title.lower()

        title = re.sub(
            r"[^a-z0-9\s]",
            " ",
            title
        )

        title = re.sub(
            r"\s+",
            " ",
            title
        )

        return title.strip()

    @classmethod
    def get_identity(cls, paper):

        doi = cls.normalize_doi(
            paper.get("doi")
        )

        if doi:
            return (
                "doi",
                doi
            )

        arxiv_id = cls.normalize_arxiv_id(
            paper.get("arxiv_id")
        )

        if arxiv_id:
            return (
                "arxiv",
                arxiv_id
            )

        openalex_id = paper.get(
            "openalex_id"
        )

        if openalex_id:
            return (
                "openalex",
                openalex_id
            )

        title = cls.normalize_title(
            paper.get("title")
        )

        year = paper.get(
            "publication_year"
        )

        return (
            "title",
            f"{title}:{year}"
        )