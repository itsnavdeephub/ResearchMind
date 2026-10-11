
import re
from datetime import datetime

from backend.external.openalex_client import OpenAlexClient
from backend.external.arxiv_client import ArxivClient
from backend.retrieval.embeddings import BGEEmbedder


class PaperDiscovery:

    STOPWORDS = {
        "a", "an", "and", "are", "as", "at", "be", "by", "for",
        "from", "in", "into", "is", "it", "of", "on", "or",
        "that", "the", "their", "this", "to", "using", "via",
        "with", "without", "based", "approach", "study",
        "analysis", "method", "methods", "application",
        "applications", "effect", "effects", "research",
        "paper", "review", "systematic"
    }

    def __init__(self):
        self.openalex = OpenAlexClient()
        self.arxiv = ArxivClient()

        print("\nLoading BGE-M3 for relevance screening...")
        self.relevance_embedder = BGEEmbedder()

    def generate_queries(self, query: str):
        """Preserve the complete user research question."""
        if not isinstance(query, str):
            return []

        query = " ".join(query.strip().split())

        return [query] if query else []

    @staticmethod
    def _title_key(title):
        if not title:
            return None

        return " ".join(str(title).lower().split())

    @staticmethod
    def _arxiv_normalize(paper):
        published = paper.get("published")
        year = None

        if published:
            try:
                year = datetime.fromisoformat(
                    published.replace("Z", "+00:00")
                ).year
            except (ValueError, TypeError, AttributeError):
                try:
                    year = int(str(published)[:4])
                except (ValueError, TypeError):
                    pass

        return {
            "source": "arxiv",
            "arxiv_id": paper.get("arxiv_id"),
            "openalex_id": None,
            "doi": paper.get("doi"),
            "title": paper.get("title"),
            "abstract": paper.get("abstract"),
            "publication_year": year,
            "publication_date": published,
            "authors": paper.get("authors", []),
            "pdf_url": paper.get("pdf_url"),
            "landing_page": paper.get("abs_url"),
            "is_open_access": True,
        }

    @staticmethod
    def _tokenize(text):
        """Convert text to lowercase alphanumeric tokens."""
        if not text:
            return []

        return re.findall(r"[a-z0-9]+", str(text).lower())

    @classmethod
    def _query_terms(cls, research_question):
        """Extract unique, meaningful terms from the query."""
        if not isinstance(research_question, str):
            return []

        tokens = cls._tokenize(research_question)

        terms = [
            token
            for token in tokens
            if token not in cls.STOPWORDS and len(token) > 1
        ]

        return list(dict.fromkeys(terms))

    @classmethod
    def relevance_score(cls, paper, research_question):
        """
        Calculate lexical relevance using title and abstract overlap.

        Title matches receive twice the weight of abstract-only matches.
        """
        query_terms = cls._query_terms(research_question)

        if not query_terms:
            return 0.0

        title = paper.get("title") or ""
        abstract = paper.get("abstract") or ""

        title_tokens = set(cls._tokenize(title))
        abstract_tokens = set(cls._tokenize(abstract))

        score = 0.0
        max_score = 2.0 * len(query_terms)

        for term in query_terms:
            if term in title_tokens:
                score += 2.0
            elif term in abstract_tokens:
                score += 1.0

        relevance = score / max_score if max_score else 0.0

        normalized_query = " ".join(
            cls._tokenize(research_question)
        )
        normalized_title = " ".join(cls._tokenize(title))
        normalized_abstract = " ".join(
            cls._tokenize(abstract)
        )

        if normalized_query:
            if normalized_query in normalized_title:
                relevance += 0.2
            elif normalized_query in normalized_abstract:
                relevance += 0.1

        return min(relevance, 1.0)

    def semantic_scores(self, papers, research_question):
        """
        Compare the query against paper titles and abstracts using BGE-M3.

        Assumes the embedder returns normalized vectors, so their dot
        product represents cosine similarity.
        """
        if not papers:
            return []

        texts = []

        for paper in papers:
            title = paper.get("title") or ""
            abstract = paper.get("abstract") or ""

            # Repeat the title to give it additional influence.
            texts.append(f"{title}. {title}. {abstract}".strip())

        query_vector = self.relevance_embedder.encode_query(
            research_question
        )

        paper_vectors = self.relevance_embedder.encode_documents(
            texts
        )

        if len(paper_vectors) != len(papers):
            raise RuntimeError(
                "Semantic embedding count does not match paper count."
            )

        scores = []

        for vector in paper_vectors:
            similarity = sum(
                q * p for q, p in zip(query_vector, vector)
            )
            scores.append(float(similarity))

        return scores

    @classmethod
    def classify_relevance(
        cls,
        paper,
        research_question,
        semantic_score=None,
        direct_threshold=0.55,
        related_threshold=0.42,
    ):
        """
        Classify a paper using semantic similarity and lexical overlap.

        Thresholds are initial heuristics, not calibrated guarantees.
        """
        lexical = cls.relevance_score(paper, research_question)

        if semantic_score is None:
            if lexical >= 0.55:
                return "direct"

            if lexical >= 0.20:
                return "related"

            return "unrelated"

        combined_score = (
            0.70 * semantic_score
            + 0.30 * lexical
        )

        if combined_score >= direct_threshold:
            return "direct"

        if combined_score >= related_threshold:
            return "related"

        return "unrelated"

    @classmethod
    def is_relevant(
        cls,
        paper,
        research_question,
        threshold=0.35,
    ):
        """Backward-compatible keyword-only relevance check."""
        return (
            cls.relevance_score(paper, research_question)
            >= threshold
        )

    @staticmethod
    def _identity(paper):
        return (
            paper.get("doi")
            or paper.get("arxiv_id")
            or paper.get("openalex_id")
            or PaperDiscovery._title_key(paper.get("title"))
        )

    def search(
        self,
        query: str,
        per_query: int = 25,
        include_related: bool = True,
    ):
        """
        Search OpenAlex and arXiv, merge duplicates, classify papers,
        and return direct matches plus optional related papers.
        """
        if not isinstance(per_query, int) or not 1 <= per_query <= 100:
            raise ValueError("per_query must be an integer between 1 and 100.")

        queries = self.generate_queries(query)

        if not queries:
            raise ValueError("Research query cannot be empty.")

        print("\nGenerated search queries:")
        for search_query in queries:
            print("  →", search_query)

        results_by_identity = {}
        title_to_identity = {}

        def add_paper(paper):
            paper = dict(paper)

            title_key = self._title_key(paper.get("title"))
            identity = self._identity(paper)

            if not identity:
                return

            identity = str(identity).strip().lower()

            # Merge records with matching titles across sources.
            existing_identity = (
                title_to_identity.get(title_key)
                if title_key
                else None
            )

            if existing_identity:
                identity = existing_identity

            if identity not in results_by_identity:
                source = paper.get("source")
                paper["sources"] = [source] if source else []
                results_by_identity[identity] = paper

            else:
                existing = results_by_identity[identity]

                source = paper.get("source")
                if source and source not in existing["sources"]:
                    existing["sources"].append(source)

                # Fill only missing metadata.
                for key, value in paper.items():
                    if key == "sources":
                        continue

                    if existing.get(key) in (None, "", []):
                        if value not in (None, "", []):
                            existing[key] = value

                if (
                    not existing.get("pdf_url")
                    and paper.get("pdf_url")
                ):
                    existing["pdf_url"] = paper["pdf_url"]

            if title_key:
                title_to_identity[title_key] = identity

        for search_query in queries:
            print(f"\nSearching OpenAlex: {search_query}")

            try:
                works = self.openalex.search(
                    query=search_query,
                    per_page=per_query,
                )

                print(f"OpenAlex found: {len(works)}")

                for work in works:
                    add_paper(self.openalex.normalize(work))

            except Exception as exc:
                print(
                    f"OpenAlex search failed for "
                    f"'{search_query}': {exc}"
                )

            print(f"\nSearching arXiv: {search_query}")

            try:
                arxiv_papers = self.arxiv.search(
                    query=search_query,
                    max_results=per_query,
                )

                print(f"arXiv found: {len(arxiv_papers)}")

                for paper in arxiv_papers:
                    add_paper(self._arxiv_normalize(paper))

            except Exception as exc:
                print(
                    f"arXiv search failed for "
                    f"'{search_query}': {exc}"
                )

        all_papers = list(results_by_identity.values())

        direct_papers = []
        related_papers = []
        unrelated_count = 0

        print("\nCalculating semantic relevance...")

        try:
            semantic_values = self.semantic_scores(
                all_papers,
                query,
            )
        except Exception as exc:
            print(f"Semantic scoring failed: {exc}")
            print("Falling back to keyword relevance.")
            semantic_values = [None] * len(all_papers)

        for paper, semantic_score in zip(
            all_papers,
            semantic_values,
        ):
            lexical_score = self.relevance_score(paper, query)

            relevance = self.classify_relevance(
                paper,
                query,
                semantic_score=semantic_score,
            )

            if semantic_score is not None:
                combined_score = (
                    0.70 * semantic_score
                    + 0.30 * lexical_score
                )
            else:
                combined_score = lexical_score

            paper["relevance"] = relevance
            paper["semantic_score"] = (
                round(semantic_score, 4)
                if semantic_score is not None
                else None
            )
            paper["keyword_score"] = round(lexical_score, 4)
            paper["relevance_score"] = round(
                combined_score, 4
            )

            if relevance == "direct":
                direct_papers.append(paper)

            elif relevance == "related":
                related_papers.append(paper)

            else:
                unrelated_count += 1

        direct_papers.sort(
            key=lambda paper: paper.get("relevance_score", 0.0),
            reverse=True,
        )
        related_papers.sort(
            key=lambda paper: paper.get("relevance_score", 0.0),
            reverse=True,
        )

        print(
            "\nCandidates before relevance filter:",
            len(all_papers),
        )
        print("Directly relevant:", len(direct_papers))
        print("Related background:", len(related_papers))
        print("Unrelated:", unrelated_count)

        if related_papers:
            print("\nRelated papers for review:")

            for paper in related_papers:
                print(
                    f" - {paper.get('title', 'Unknown title')} "
                    f"(score: {paper.get('relevance_score')})"
                )

        # FIX: include_related now actually controls the returned results.
        if include_related:
            selected_papers = direct_papers + related_papers
        else:
            selected_papers = direct_papers

        selected_papers.sort(
            key=lambda paper: paper.get("relevance_score", 0.0),
            reverse=True,
        )

        print(
            f"Returning {len(selected_papers)} relevant papers "
            f"(include_related={include_related})."
        )

        return selected_papers
