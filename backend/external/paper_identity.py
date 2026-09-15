import re
from typing import Optional


def normalize_doi(doi: Optional[str]) -> Optional[str]:
    """
    Normalize a DOI into a canonical form.

    Examples:
        10.1234/ABC.DEF
        https://doi.org/10.1234/ABC.DEF
        http://dx.doi.org/10.1234/ABC.DEF

    All become:
        10.1234/abc.def
    """

    if not doi:
        return None

    doi = str(doi).strip()

    if not doi:
        return None

    # Remove common DOI URL prefixes
    doi = re.sub(
        r"^https?://(dx\.)?doi\.org/",
        "",
        doi,
        flags=re.IGNORECASE,
    )

    # Remove optional "doi:" prefix
    doi = re.sub(
        r"^doi:\s*",
        "",
        doi,
        flags=re.IGNORECASE,
    )

    # Remove surrounding whitespace
    doi = doi.strip()

    # Remove trailing punctuation commonly introduced by citations
    doi = doi.rstrip(".,;")

    if not doi:
        return None

    return doi.lower()


def normalize_arxiv_id(arxiv_id: Optional[str]) -> Optional[str]:
    """
    Normalize an arXiv identifier.
    """

    if not arxiv_id:
        return None

    arxiv_id = str(arxiv_id).strip()

    if not arxiv_id:
        return None

    arxiv_id = re.sub(
        r"^https?://arxiv\.org/abs/",
        "",
        arxiv_id,
        flags=re.IGNORECASE,
    )

    arxiv_id = re.sub(
        r"^arxiv:\s*",
        "",
        arxiv_id,
        flags=re.IGNORECASE,
    )

    return arxiv_id.strip().lower()


def normalize_openalex_id(openalex_id: Optional[str]) -> Optional[str]:
    """
    Normalize an OpenAlex work identifier.
    """

    if not openalex_id:
        return None

    openalex_id = str(openalex_id).strip()

    if not openalex_id:
        return None

    # Accept either:
    # https://openalex.org/W123456789
    # openalex:W123456789
    # W123456789

    openalex_id = re.sub(
        r"^https?://openalex\.org/",
        "",
        openalex_id,
        flags=re.IGNORECASE,
    )

    openalex_id = re.sub(
        r"^openalex:\s*",
        "",
        openalex_id,
        flags=re.IGNORECASE,
    )

    return openalex_id.strip().upper()


def normalize_title(title: Optional[str]) -> str:
    """
    Normalize a paper title for deduplication/comparison.
    """

    if not title:
        return ""

    title = str(title).strip().lower()

    # Collapse whitespace
    title = re.sub(r"\s+", " ", title)

    # Remove common punctuation
    title = re.sub(r"[^\w\s]", "", title)

    return title.strip()


def get_identity_key(
    doi: Optional[str] = None,
    openalex_id: Optional[str] = None,
    arxiv_id: Optional[str] = None,
) -> Optional[str]:
    """
    Return the strongest available stable paper identity.

    Priority:
        DOI > OpenAlex ID > arXiv ID
    """

    normalized_doi = normalize_doi(doi)
    if normalized_doi:
        return f"doi:{normalized_doi}"

    normalized_openalex = normalize_openalex_id(openalex_id)
    if normalized_openalex:
        return f"openalex:{normalized_openalex}"

    normalized_arxiv = normalize_arxiv_id(arxiv_id)
    if normalized_arxiv:
        return f"arxiv:{normalized_arxiv}"

    return None