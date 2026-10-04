import re
from typing import Optional


def extract_title(markdown: str) -> Optional[str]:

    lines = [
        line.strip()
        for line in markdown.splitlines()
        if line.strip()
    ]

    for line in lines:

        if line.startswith("# "):

            return line[2:].strip()

    return None


def extract_abstract(markdown: str) -> Optional[str]:

    pattern = re.compile(
        r"#+\s*abstract\s*\n(.*?)(?=\n#+\s|\Z)",
        re.IGNORECASE | re.DOTALL
    )

    match = pattern.search(markdown)

    if match:

        return match.group(1).strip()

    return None


def extract_doi(markdown: str) -> Optional[str]:

    pattern = re.compile(
        r"(10\.\d{4,9}/[-._;()/:A-Z0-9]+)",
        re.IGNORECASE
    )

    match = pattern.search(markdown)

    if match:

        return match.group(1).rstrip(
            ".,;)"
        )

    return None


def extract_year(markdown: str) -> Optional[int]:

    years = re.findall(
        r"\b(19|20)\d{2}\b",
        markdown
    )

    if not years:
        return None

    # Better year extraction will be added later.
    matches = re.findall(
        r"\b(?:19|20)\d{2}\b",
        markdown
    )

    if matches:

        return int(matches[0])

    return None