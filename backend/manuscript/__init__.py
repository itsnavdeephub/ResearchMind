"""Manuscript Studio package for ResearchMind."""

from backend.manuscript.citation_manager import CitationManager
from backend.manuscript.contribution_generator import ContributionGenerator
from backend.manuscript.dataset_recommender import DatasetRecommender
from backend.manuscript.evidence_collector import EvidenceCollector
from backend.manuscript.experiment_design_service import ExperimentDesignService
from backend.manuscript.experiment_tracker import ExperimentTracker
from backend.manuscript.export_engine import ExportEngine
from backend.manuscript.gap_analysis_service import GapAnalysisService
from backend.manuscript.hypothesis_generator import HypothesisGenerator
from backend.manuscript.hypothesis_validator import HypothesisValidator
from backend.manuscript.journal_formatter import (
    CitationStyleEngine,
    JournalFormattingEngine,
    get_available_publishers,
    get_publisher_profile,
)
from backend.manuscript.journal_registry import JournalManager
from backend.manuscript.journal_retrieval import JournalTemplateFetcher
from backend.manuscript.manuscript_manager import ManuscriptManager
from backend.manuscript.manuscript_validator import ManuscriptValidator
from backend.manuscript.novelty_analyzer import NoveltyAnalyzer
from backend.manuscript.paper_writer import PaperWriter
from backend.manuscript.section_generator import SectionGenerator
from backend.manuscript.submission_validator import SubmissionReadinessValidator
from backend.manuscript.template_library import TemplateLibrary
from backend.manuscript.validation_orchestrator import ValidationOrchestrator
from backend.manuscript.writing_engine import AcademicWritingEngine

__all__ = [
    "ManuscriptManager",
    "PaperWriter",
    "SectionGenerator",
    "AcademicWritingEngine",
    "ValidationOrchestrator",
    "EvidenceCollector",
    "CitationManager",
    "ManuscriptValidator",
    "GapAnalysisService",
    "NoveltyAnalyzer",
    "ContributionGenerator",
    "HypothesisGenerator",
    "HypothesisValidator",
    "DatasetRecommender",
    "ExperimentDesignService",
    "ExperimentTracker",
    "JournalManager",
    "JournalTemplateFetcher",
    "TemplateLibrary",
    "JournalFormattingEngine",
    "CitationStyleEngine",
    "ExportEngine",
    "SubmissionReadinessValidator",
    "get_publisher_profile",
    "get_available_publishers",
]
