from dataclasses import dataclass, field
from typing import Optional


@dataclass
class DocumentSection:

    title: str

    content: str

    level: int = 1

    page: Optional[int] = None


@dataclass
class ResearchDocument:

    document_id: str

    filename: str

    title: Optional[str] = None

    authors: list[str] = field(
        default_factory=list
    )

    abstract: Optional[str] = None

    publication_year: Optional[int] = None

    doi: Optional[str] = None

    sections: list[DocumentSection] = field(
        default_factory=list
    )

    references: list[str] = field(
        default_factory=list
    )

    images: list[str] = field(
        default_factory=list
    )