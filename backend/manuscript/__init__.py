"""Manuscript Studio package for ResearchMind."""

from backend.manuscript.citation_manager import CitationManager
from backend.manuscript.evidence_collector import EvidenceCollector
from backend.manuscript.journal_formatter import get_publisher_profile, get_available_publishers
from backend.manuscript.manuscript_manager import ManuscriptManager
from backend.manuscript.manuscript_validator import ManuscriptValidator
from backend.manuscript.paper_writer import PaperWriter
from backend.manuscript.section_generator import SectionGenerator

__all__ = [
    "ManuscriptManager",
    "PaperWriter",
    "SectionGenerator",
    "EvidenceCollector",
    "CitationManager",
    "ManuscriptValidator",
    "get_publisher_profile",
    "get_available_publishers",
]
