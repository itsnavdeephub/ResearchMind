
from typing import Any, TypedDict

from langgraph.graph import END, START, StateGraph

from backend.agents.planner import PlannerAgent
from backend.agents.reader import ReaderAgent
from backend.agents.verifier import VerifierAgent
from backend.agents.gap_analyzer import GapAnalyzer


class ResearchState(TypedDict, total=False):
    """Shared state passed between ResearchMind workflow nodes."""

    query: str
    evidence: list[dict[str, Any]]
    plan: list[str]
    summary: str
    verification: dict[str, Any]
    potential_research_gaps: list[str]
    errors: list[str]


class ResearchLangGraphWorkflow:
    """Coordinate ResearchMind agents using a compiled LangGraph."""

    def __init__(
        self,
        retriever: Any,
        planner: Any = None,
        reader: Any = None,
        verifier: Any = None,
        gap_analyzer: Any = None,
        candidate_k: int = 20,
        final_k: int = 5,
    ):
        if retriever is None:
            raise ValueError("A configured ResearchRetriever is required.")

        if candidate_k <= 0 or final_k <= 0 or final_k > candidate_k:
            raise ValueError(
                "Require candidate_k > 0 and 0 < final_k <= candidate_k."
            )

        self.retriever = retriever
        self.planner = planner or PlannerAgent()
        self.reader = reader or ReaderAgent()
        self.verifier = verifier or VerifierAgent()
        self.gap_analyzer = gap_analyzer or GapAnalyzer()

        self.candidate_k = candidate_k
        self.final_k = final_k

        self.graph = self._build_graph()

    def _retrieve_node(self, state: ResearchState) -> dict:
        """Retrieve and rerank evidence using the existing retrieval stack."""
        evidence = self.retriever.search(
            query=state["query"],
            candidate_k=self.candidate_k,
            final_k=self.final_k,
        )
        return {"evidence": evidence}

    def _plan_node(self, state: ResearchState) -> dict:
        """Create a plan using the query and retrieved evidence."""
        plan = self.planner.plan(
            state["query"],
            state.get("evidence", []),
        )
        return {"plan": plan}

    def _read_node(self, state: ResearchState) -> dict:
        """Generate an answer from the retrieved evidence."""
        summary = self.reader.read(
            state["query"],
            state.get("evidence", []),
        )
        return {"summary": summary}

    def _verify_node(self, state: ResearchState) -> dict:
        """Verify the generated answer against retrieved evidence."""
        verification = self.verifier.verify(
            state["query"],
            state.get("summary", ""),
            state.get("evidence", []),
        )
        return {"verification": verification}

    def _gap_analysis_node(self, state: ResearchState) -> dict:
        """Identify potential gaps without discarding other agent results."""
        try:
            gaps = self.gap_analyzer.detect_gaps(
                state["query"],
                state.get("evidence", []),
            )
            return {"potential_research_gaps": gaps}

        except Exception as exc:
            errors = list(state.get("errors", []))
            errors.append(
                f"Gap analysis failed: {type(exc).__name__}: {exc}"
            )
            return {
                "potential_research_gaps": [],
                "errors": errors,
            }

    def _build_graph(self):
        builder = StateGraph(ResearchState)

        builder.add_node("retrieve", self._retrieve_node)
        builder.add_node("plan", self._plan_node)
        builder.add_node("read", self._read_node)
        builder.add_node("verify", self._verify_node)
        builder.add_node("analyze_gaps", self._gap_analysis_node)

        builder.add_edge(START, "retrieve")
        builder.add_edge("retrieve", "plan")
        builder.add_edge("plan", "read")
        builder.add_edge("read", "verify")
        builder.add_edge("verify", "analyze_gaps")
        builder.add_edge("analyze_gaps", END)

        return builder.compile()

    def run(self, query: str) -> dict[str, Any]:
        """Run the workflow for a research question."""
        if not isinstance(query, str) or not query.strip():
            raise ValueError("The research query must not be empty.")

        initial_state: ResearchState = {
            "query": query.strip(),
            "errors": [],
        }

        final_state = self.graph.invoke(initial_state)

        return {
            "query": final_state.get("query"),
            "plan": final_state.get("plan", []),
            "summary": final_state.get("summary", ""),
            "verification": final_state.get("verification", {}),
            "potential_research_gaps": final_state.get(
                "potential_research_gaps", []
            ),
            "results": final_state.get("evidence", []),
            "errors": final_state.get("errors", []),
        }
