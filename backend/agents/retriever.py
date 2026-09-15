from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from backend.workflow.graph import ResearchPipeline


class RetrievalAgent:
    """Thin wrapper around the retrieval pipeline for the agent layer."""

    def __init__(self, pipeline: "ResearchPipeline | None" = None):
        if pipeline is None:
            from backend.workflow.graph import ResearchPipeline
            pipeline = ResearchPipeline()
        self.pipeline = pipeline

    def retrieve(self, query: str, candidate_k: int = 20, final_k: int = 5):
        return self.pipeline.answer_query(
            query=query,
            candidate_k=candidate_k,
            final_k=final_k,
        )
