from report_builder.common import add_chapter_title, add_sec_heading, add_p

def build_chapter6(doc):
    # Strictly not exceeding two pages as per GNDEC Major Project Report Rule 8
    add_chapter_title(doc, "6", "Conclusion and Future Scope")
    
    # -------------------------------------------------------------
    # 6.1 Conclusion
    # -------------------------------------------------------------
    add_sec_heading(doc, "6.1 Conclusion")
    
    add_p(doc,
        "The ResearchMind project successfully conceptualized, implemented, and empirically validated an innovative, production-grade, multi-agent "
        "academic intelligence system powered by Knowledge Graph Retrieval-Augmented Generation (GraphRAG). Motivated by the acute challenge of scientific "
        "information overload, the context-fragmentation pathologies of naive vector retrieval, and the alarming prevalence of hallucinated citations in "
        "commercial large language models, ResearchMind establishes an authoritative, reproducible paradigm for autonomous literature analysis. "
        "The project has definitively accomplished all three of its foundational scientific objectives:")

    add_p(doc,
        "First, the project automated end-to-end academic paper processing through the integration of the MinerU deep layout analysis engine and PyMuPDF, "
        "converting chaotic multi-column PDFs into clean, section-delimited text hierarchies. The ResearchExtractor agent successfully extracts empirical "
        "benchmarks, algorithmic methods, quantitative findings, explicit author limitations, and observed failure modes, automatically resolving colloquial "
        "dataset names into standardized canonical benchmark identities with verified repository links.")

    add_p(doc,
        "Second, the project engineered an interactive research assistant leveraging dual-store Knowledge GraphRAG, seamlessly fusing 1,024-dimensional "
        "BGE-M3 dense embeddings in Qdrant with topological Paper, Section, and Chunk graph nodes in Neo4j. A decentralized multi-agent consortium "
        "(Reader, Planner, Comparison, Gap Analyzer, and Verifier) orchestrates conversational query rewriting, publication-grade comparative matrix compilation, "
        "falsifiable hypothesis blueprinting, and multi-class citation veracity auditing, backed by deterministic fallbacks to guarantee robust execution.")

    add_p(doc,
        "Third, systematic empirical evaluations benchmarking ResearchMind against leading state-of-the-art models (ChatGPT-4o, Elicit, Semantic Scholar, "
        "Connected Papers, and Naive RAG) demonstrated decisive performance superiority. ResearchMind achieved an outstanding passage retrieval NDCG@5 "
        "of 0.884, Precision@5 of 0.862, and MRR of 0.895, representing a 44.4% relative gain over standard RAG. In citation veracity testing, ResearchMind "
        "slashed factual hallucinations to 3.8% (versus 22.0% in ChatGPT-4o) with zero phantom citations and attained an automated claim verification F1 "
        "score of 0.91. Operating entirely on local hardware with zero external API fees, ResearchMind provides an accessible, privacy-preserving, "
        "and transformative intelligence platform for modern academic research.")

    # -------------------------------------------------------------
    # 6.2 Future Scope
    # -------------------------------------------------------------
    add_sec_heading(doc, "6.2 Future Scope")
    
    add_p(doc,
        "While ResearchMind achieves state-of-the-art performance across core academic tasks, several promising avenues for future research and "
        "engineering extensions present themselves:")

    add_p(doc,
        "1. Multimodal Scientific Figure and Diagram Reasoning: While the current MinerU layout pipeline detects and segments figure bounding boxes, "
        "future work will integrate multimodal vision-language models (such as Qwen-VL or LLaVA-Med) to directly interpret complex scientific plots, "
        "fused microscopic imaging modalities, and architectural circuit schematics during retrieval and comparison.")

    add_p(doc,
        "2. Automated Knowledge Graph Entity Extraction & Cross-Document Fusion: Extending the Neo4j schema beyond structural document containers "
        "(Paper, Section, Chunk) to automatically extract fine-grained scientific entity triples (e.g., (:Method)-[:EVALUATED_ON]->(:Benchmark), "
        "(:Architecture)-[:OUTPERFORMS]->(:Baseline)) via named entity recognition and relation extraction models, enabling global cross-literature "
        "reasoning over millions of entities.")

    add_p(doc,
        "3. Live Code Execution and Experimental Replication Sandbox: Integrating an isolated Docker-based execution sandbox allowing the ExperimentAgent "
        "to automatically generate, execute, and validate baseline Python evaluation scripts directly against open benchmark repositories (e.g., HuggingFace, Kaggle).")

    add_p(doc,
        "4. Multilingual Scientific Support: Leveraging the multi-lingual embedding capabilities of BGE-M3 to support literature synthesis across "
        "non-English scholarly corpora, particularly Chinese, German, and French scientific publications.")

print("Chapter 6 module loaded.")
