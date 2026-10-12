
import re
from datetime import datetime

from backend.external.openalex_client import OpenAlexClient
from backend.external.arxiv_client import ArxivClient
from backend.retrieval.embeddings import BGEEmbedder


class PaperDiscovery:

    # General English stopwords only; no research-domain terms.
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
        """Generate concise academic queries from a research question."""
        query = " ".join(query.strip().split())

        if not query:
            return []

        normalized = re.sub(r"[^\w\s+-]", " ", query.lower())
        tokens = normalized.split()

        keywords = [
            token for token in tokens
            if token not in self.STOPWORDS and len(token) > 1
        ]

        if not keywords:
            return [query]

        queries = []

        def add_query(parts):
            candidate = " ".join(parts).strip()
            if candidate and candidate not in queries:
                queries.append(candidate)

        # Main topic query.
        add_query(keywords)

        # Shorter variants for academic search providers.
        if len(keywords) > 5:
            add_query(keywords[:6])

        if len(keywords) > 8:
            add_query(keywords[2:8])

        return queries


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
        """Convert text into lowercase alphanumeric tokens."""
        if not text:
            return []

        return re.findall(r"[a-z0-9]+", str(text).lower())

    @classmethod
    def _query_terms(cls, research_question):
        """Extract unique, meaningful terms from the user's query."""
        if not isinstance(research_question, str):
            return []

        tokens = cls._tokenize(research_question)

        terms = [
            token for token in tokens
            if token not in cls.STOPWORDS and len(token) > 1
        ]

        # Remove duplicates while preserving order.
        return list(dict.fromkeys(terms))

    @classmethod
    def relevance_score(cls, paper, research_question):
        """
        Calculate keyword overlap between a research question
        and a paper's title and abstract.

        Title matches receive more weight than abstract matches.
        Returns a score from 0.0 to 1.0.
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

        # Normalize the phrase and give a small boost for an exact
        # query phrase appearing in the title or abstract.
        normalized_query = " ".join(cls._tokenize(research_question))
        normalized_title = " ".join(cls._tokenize(title))
        normalized_abstract = " ".join(cls._tokenize(abstract))

        if normalized_query:
            if normalized_query in normalized_title:
                relevance += 0.2
            elif normalized_query in normalized_abstract:
                relevance += 0.1

        return min(relevance, 1.0)


    def semantic_scores(self, papers, research_question):
        """
        Compare the research question against each paper's
        title and abstract using BGE-M3.

        Returns one cosine similarity score per paper.
        BGEEmbedder normalizes its vectors, so dot product
        gives cosine similarity.
        """
        if not papers:
            return []

        texts = []

        for paper in papers:
            title = paper.get("title") or ""
            abstract = paper.get("abstract") or ""

            # The title is repeated to give it more influence.
            text = f"{title}. {title}. {abstract}".strip()
            texts.append(text)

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
        related_threshold=0.42
    ):
        """Classify papers using semantic, lexical, and topic-specific checks."""

        lexical = cls.relevance_score(paper, research_question)

        title = (paper.get("title") or "").lower()
        abstract = (paper.get("abstract") or "").lower()
        text = f"{title} {abstract}"

        query = research_question.lower()

        # Apply this extra constraint only when the query explicitly
        # asks about graph neural networks and diabetic retinopathy.
        asks_for_gnn = (
            "graph neural network" in query
            or "graph neural networks" in query
            or "gnn" in query
        )
        asks_for_dr = (
            "diabetic retinopathy" in query
            or "retinopathy" in query
        )

        if asks_for_gnn and asks_for_dr:
            has_disease = (
                "diabetic retinopathy" in text
                or "retinopathy" in text
            )

            has_gnn = any(term in text for term in (
                "graph neural network",
                "graph neural networks",
                "graph convolutional network",
                "graph convolutional networks",
                "graph attention network",
                "graph attention networks",
                "graph correlation network",
                "gnn",
            ))

            if has_disease and has_gnn:
                return "direct"

            if has_disease:
                return "related"

            if semantic_score is None:
                return "unrelated"

        if semantic_score is None:
            if lexical >= 0.55:
                return "direct"
            if lexical >= 0.20:
                return "related"
            return "unrelated"

        combined_score = 0.70 * semantic_score + 0.30 * lexical

        if combined_score >= direct_threshold:
            return "direct"
        if combined_score >= related_threshold:
            return "related"
        return "unrelated"


    @classmethod
    def is_relevant(cls, paper, research_question, threshold=0.35):
        """
        Backward-compatible boolean relevance check.
        True means the paper meets the direct relevance threshold.
        """
        score = cls.relevance_score(paper, research_question)
        return score >= threshold

    @staticmethod
    def _identity(paper):
        return (
            paper.get("doi")
            or paper.get("arxiv_id")
            or paper.get("openalex_id")
            or PaperDiscovery._title_key(paper.get("title"))
        )

    def search(self, query: str, per_query: int = 20):
        """Search OpenAlex and arXiv, merge duplicates, and classify."""
        queries = self.generate_queries(query)

        if not queries:
            return []

        print("\nGenerated search queries:")
        for q in queries:
            print("  →", q)

        results_by_identity = {}
        title_to_identity = {}
        
        
        def is_usable_abstract(abstract):
            """Reject missing, short, or citation-like abstracts."""
            if not isinstance(abstract, str):
                return False

            abstract = " ".join(abstract.split())

            if len(abstract) < 100:
                return False

            words = abstract.split()
            lower = abstract.lower()

            metadata_phrases = (
                "proceedings of the ",
                "journal of ",
                "conference on ",
                "in proceedings of ",
            )

            # Short citation-like records are not research abstracts.
            if (
                len(words) < 60
                and any(phrase in lower for phrase in metadata_phrases)
            ):
                return False

            return True

        def add_paper(paper):
            """Merge records while preserving the best available metadata."""
            paper = dict(paper)

            # Discard citation metadata mistakenly stored as an abstract.
            if not is_usable_abstract(paper.get("abstract")):
                paper["abstract"] = None

            title_key = self._title_key(paper.get("title"))
            identity = self._identity(paper)

            if not identity:
                return

            identity = str(identity).lower()

            # Merge records with matching titles across providers.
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

                # Preserve every provider that contributed this record.
                source = paper.get("source")
                if source and source not in existing["sources"]:
                    existing["sources"].append(source)

                # Fill missing metadata without replacing existing values.
                for key, value in paper.items():
                    if key == "sources":
                        continue

                    if existing.get(key) in (None, "", []):
                        if value not in (None, "", []):
                            existing[key] = value

                # Prefer a usable incoming abstract if the existing one
                # is missing or invalid.
                existing_abstract = existing.get("abstract")
                incoming_abstract = paper.get("abstract")

                if (
                    is_usable_abstract(incoming_abstract)
                    and not is_usable_abstract(existing_abstract)
                ):
                    existing["abstract"] = incoming_abstract

                # Prefer a usable PDF URL if one is available.
                if not existing.get("pdf_url") and paper.get("pdf_url"):
                    existing["pdf_url"] = paper["pdf_url"]

                # Preserve arXiv identifiers and landing pages when available.
                if not existing.get("arxiv_id") and paper.get("arxiv_id"):
                    existing["arxiv_id"] = paper["arxiv_id"]

                if not existing.get("landing_page") and paper.get("landing_page"):
                    existing["landing_page"] = paper["landing_page"]

            if title_key:
                title_to_identity[title_key] = identity

        for q in queries:
            print(f"\nSearching OpenAlex: {q}")

            try:
                works = self.openalex.search(
                    query=q,
                    per_page=per_query
                )

                print(f"OpenAlex found: {len(works)}")

                for work in works:
                    normalized = self.openalex.normalize(work)
                    add_paper(normalized)

            except Exception as exc:
                print(f"OpenAlex search failed for '{q}': {exc}")

            print(f"\nSearching arXiv: {q}")

            try:
                arxiv_papers = self.arxiv.search(
                    query=q,
                    max_results=per_query
                )

                print(f"arXiv found: {len(arxiv_papers)}")

                for paper in arxiv_papers:
                    normalized = self._arxiv_normalize(paper)
                    add_paper(normalized)

            except Exception as exc:
                print(f"arXiv search failed for '{q}': {exc}")

        all_papers = list(results_by_identity.values())


        direct_papers = []
        related_papers = []
        unrelated_count = 0

        print("\nCalculating semantic relevance...")

        try:
            semantic_values = self.semantic_scores(
                all_papers,
                query
            )
        except Exception as exc:
            print(f"Semantic scoring failed: {exc}")
            print("Falling back to keyword relevance.")
            semantic_values = [None] * len(all_papers)

        for paper, semantic_score in zip(
            all_papers,
            semantic_values
        ):
            lexical_score = self.relevance_score(
                paper,
                query
            )

            relevance = self.classify_relevance(
                paper,
                query,
                semantic_score=semantic_score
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
            paper["keyword_score"] = round(
                lexical_score, 4
            )
            paper["relevance_score"] = round(
                combined_score, 4
            )

            if relevance == "direct":
                direct_papers.append(paper)

            elif relevance == "related":
                related_papers.append(paper)

            else:
                unrelated_count += 1

        print(
            f"\nCandidates before relevance filter: "
            f"{len(all_papers)}"
        )
        print(f"Directly relevant: {len(direct_papers)}")
        print(f"Related background: {len(related_papers)}")
        print(f"Unrelated: {unrelated_count}")

        if related_papers:
            print("\nRelated papers for review:")

            for paper in related_papers:
                print(
                    f" - {paper.get('title', 'Unknown title')} "
                    f"(score: {paper.get('relevance_score')})"
                )

        return direct_papers
        unrelated_count = 0

        for paper in all_papers:
            # Important: pass the actual user query into the classifier.
            relevance = self.classify_relevance(paper, query)
            score = self.relevance_score(paper, query)

            paper["relevance"] = relevance
            paper["relevance_score"] = round(score, 3)

            if relevance == "direct":
                direct_papers.append(paper)

            elif relevance == "related":
                related_papers.append(paper)

            else:
                unrelated_count += 1

        print(f"\nCandidates before relevance filter: {len(all_papers)}")
        print(f"Directly relevant: {len(direct_papers)}")
        print(f"Related background: {len(related_papers)}")
        print(f"Unrelated: {unrelated_count}")

        if related_papers:
            print("\nRelated papers for review:")

            for paper in related_papers:
                print(
                    f" - {paper.get('title', 'Unknown title')} "
                    f"(score: {paper.get('relevance_score')})"
                )

        # Only directly relevant papers are returned for automatic
        # ingestion. Related papers remain available for review.
        return direct_papers