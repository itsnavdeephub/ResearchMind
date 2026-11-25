from report_builder.common import (
    add_chapter_title, add_sec_heading, add_subsec_heading, add_subsubsec_heading, 
    add_p, add_fig, add_tbl
)

def build_chapter4(doc):
    add_chapter_title(doc, "4", "Implementation and Testing")
    
    # -------------------------------------------------------------
    # 4.1 Introduction to Languages, IDEs, Tools and Technologies
    # -------------------------------------------------------------
    add_sec_heading(doc, "4.1 Introduction to Languages, IDE’s, Tools and Technologies used for Project work")
    
    add_p(doc,
        "The implementation of ResearchMind required the integration of modern, production-grade programming languages, development frameworks, "
        "vector database engines, graph database systems, deep-learning models, and testing suites. The development environment was established "
        "on an Ubuntu 22.04 LTS Linux workstation equipped with an Intel Core i9-13900K processor (24 cores, 32 threads), 64 GB DDR5 RAM, "
        "a 2 TB NVMe PCIe Gen4 solid-state drive, and an NVIDIA GeForce RTX 3090 GPU with 24 GB GDDR6X VRAM running CUDA 12.2 and cuDNN 8.9. "
        "Table 4.1 outlines the primary technical stack, versions, and architectural roles of each technology employed in the project.")

    tech_stack_data = [
        ("Python 3.11 / 3.13", "Core Programming Language", "Provides robust asynchronous concurrency, modern type hinting, and native PyTorch CUDA acceleration."),
        ("FastAPI 0.115+", "Backend REST API Framework", "High-performance asynchronous web framework handling routing, Pydantic validation, CORS middleware, and streaming responses."),
        ("Uvicorn (Standard)", "ASGI Web Server", "Lightning-fast ASGI server running event loops on uvloop and httptools, hosting the backend at port 8000."),
        ("Pydantic v2 & Pydantic-Settings", "Data Validation & Configuration", "Enforces strict runtime type validation, request/response serialization, and environment configuration (.env)."),
        ("Qdrant 1.9+ (Vector Engine)", "Vector Database", "Rust-engineered high-throughput vector database managing HNSW cosine indexing over 1,024-dim dense embeddings."),
        ("Neo4j Enterprise 5.x", "Property Graph Database", "ACID-compliant graph database managing Paper, Section, and Chunk topological nodes and Cypher graph traversals."),
        ("BAAI BGE-M3", "Dense Embedding Model", "State-of-the-art 1,024-dimensional embedding model supporting multi-lingual, dense, and multi-vector representations."),
        ("Qwen-Research (Local LLM)", "Generative Foundation Model", "Instruction-tuned local scientific LLM hosted via an OpenAI-compatible HTTP inference daemon at port 8100."),
        ("MinerU & PyMuPDF (fitz)", "PDF Layout Parsing Engines", "Deep-learning layout analysis and fast C-based PDF text/image extraction converting multi-column PDFs to clean JSON."),
        ("Rank-BM25", "Sparse Lexical Search Engine", "Implements Okapi BM25 probabilistic relevance ranking algorithm over retrieved candidate passage tokens."),
        ("LangGraph & LangChain-Core", "Agent Orchestration Framework", "Orchestrates multi-agent cyclic workflows, conversation state persistence, and inter-agent coordination."),
        ("TailwindCSS & Marked.js", "Frontend UI & Markdown Rendering", "Utility-first CSS styling and secure, sanitized client-side markdown rendering for publication-grade research outputs."),
        ("Pytest & HTTPX", "Testing & Verification Frameworks", "Automated unit, integration, and load testing framework validating endpoints, database transactions, and agent fallbacks."),
        ("Visual Studio Code & Git", "Development IDE & Version Control", "Integrated Development Environment with Python virtual environment management and Git version control."),
    ]
    add_tbl(doc, "Table 4.1: Comprehensive Technical Specifications of Development Languages, Tools, and Libraries",
            ["Technology / Library", "Architectural Role", "Operational Justification and Technical Role"],
            tech_stack_data, col_widths=[1.8, 1.8, 3.4])

    add_p(doc,
        "The interaction among these technologies is governed by strict asynchronous decoupling. FastAPI manages client web requests without "
        "blocking, offloading CPU-intensive embedding generation and Cypher query execution to managed threadpools via fastapi.concurrency.run_in_threadpool. "
        "Database connections are pooled: QdrantClient uses persistent HTTP/gRPC channels, while the Neo4j Python driver maintains an active "
        "connection pool with automatic transaction retry logic (connection_timeout=2.0s, max_transaction_retry_time=2.0s). This architecture guarantees "
        "sub-second responsiveness even under high concurrent query loads.")

    # -------------------------------------------------------------
    # 4.2 Algorithm and Pseudocode Used
    # -------------------------------------------------------------
    add_sec_heading(doc, "4.2 Algorithm/Pseudocode used")
    
    add_p(doc,
        "The intellectual core of ResearchMind is governed by five primary algorithms designed to solve the foundational challenges of literature retrieval, "
        "conversational anaphora resolution, structured scientific extraction, empirical claim auditing, and automated research gap discovery.")

    # 4.2.1 Algorithm 4.1
    add_subsec_heading(doc, "4.2.1 Algorithm 4.1: Hybrid Dense-Sparse GraphRAG Retrieval Protocol")
    add_p(doc,
        "Standard dense retrieval evaluates query-passage similarity in a continuous semantic space but frequently overlooks exact technical keyword matches "
        "(such as model hyperparameters or gene names). Conversely, pure sparse retrieval (BM25) fails on synonymous phrasing. Furthermore, neither "
        "approach retains document-level structural awareness. Algorithm 4.1 formalizes the multi-stage Hybrid GraphRAG Retrieval Protocol implemented "
        "in backend/workflow/graph.py and backend/graph/graph_retriever.py.")

    add_fig(doc, "fig4_1_retrieval_flowchart.png", 
            "Figure 4.1: Flowchart of Hybrid Dense-Sparse GraphRAG Retrieval and Re-ranking Protocol", width_inches=5.8)

    add_p(doc,
        "The mathematical formulation of the hybrid scoring protocol is defined as follows. Given a user query Q and candidate document chunk d, "
        "the dense similarity score S_dense(Q, d) is computed as the cosine similarity between their normalized 1,024-dimensional BGE-M3 embeddings u = f(Q) "
        "and v = f(d):\n"
        "S_dense(Q, d) = (u . v) / (||u||_2 * ||v||_2)\n\n"
        "The sparse lexical relevance score S_sparse(Q, d) is computed using the Okapi BM25 probabilistic relevance formula:\n"
        "S_sparse(Q, d) = sum_{t in Q} IDF(t) * [f(t, d) * (k_1 + 1)] / [f(t, d) + k_1 * (1 - b + b * (|d| / avgdl))]\n"
        "where k_1 = 1.5, b = 0.75, |d| is the document chunk length in words, avgdl is the average chunk length across the corpus, "
        "f(t, d) is the term frequency of term t in chunk d, and IDF(t) = ln[(N - n(t) + 0.5) / (n(t) + 0.5) + 1].\n\n"
        "The hybrid composite score S_final(Q, d) combines dense and normalized sparse scores using an empirical tuning parameter alpha = 0.70:\n"
        "S_final(Q, d) = alpha * S_dense(Q, d) + (1 - alpha) * S_sparse(Q, d)")

    add_p(doc,
        "Algorithm 4.1: Hybrid Dense-Sparse GraphRAG Retrieval Protocol\n"
        "Input: User natural language query Q, candidate limit K_c (default = 20), final evidence limit K_f (default = 5)\n"
        "Output: Ranked list of enriched evidence passages E* = {e_1, e_2, ..., e_{K_f}}\n"
        "1:  v_q <- BGEEmbedder.encode_query(Q)  // Generate 1024-dim normalized query embedding\n"
        "2:  P_dense <- QdrantClient.search(collection='researchmind_papers', vector=v_q, limit=K_c)\n"
        "3:  Candidate_Pool <- EmptyList()\n"
        "4:  FOR each candidate point p in P_dense DO:\n"
        "5:      c_id <- p.payload.chunk_id\n"
        "6:      // Execute Cypher traversal to expand structural graph context in Neo4j\n"
        "7:      context <- Neo4j.run(\"MATCH (p:Paper)-[:HAS_CHUNK]->(c:Chunk {id: $c_id})\n"
        "                           OPTIONAL MATCH (c)-[:BELONGS_TO]->(s:Section)\n"
        "                           OPTIONAL MATCH (c)-[:NEXT_CHUNK]->(next:Chunk)\n"
        "                           RETURN p.title AS title, p.doi AS doi, s.name AS section, next.text AS next_text\",\n"
        "                           c_id=c_id).single()\n"
        "8:      enriched_chunk <- Merge(p.payload, context)\n"
        "9:      Candidate_Pool.append(enriched_chunk)\n"
        "10: END FOR\n"
        "11: // Execute sparse BM25 lexical re-ranking\n"
        "12: tokenized_corpus <- [Tokenize(chunk.text) for chunk in Candidate_Pool]\n"
        "13: bm25_engine <- BM25Okapi(tokenized_corpus)\n"
        "14: S_sparse <- bm25_engine.get_scores(Tokenize(Q))\n"
        "15: S_sparse_norm <- Normalize(S_sparse)  // Min-max scale to [0.0, 1.0]\n"
        "16: FOR i = 1 to Length(Candidate_Pool) DO:\n"
        "17:     S_dense_i <- Candidate_Pool[i].cosine_score\n"
        "18:     S_final_i <- 0.70 * S_dense_i + 0.30 * S_sparse_norm[i]\n"
        "19:     Candidate_Pool[i].hybrid_score <- S_final_i\n"
        "20: END FOR\n"
        "21: Sort Candidate_Pool in descending order of hybrid_score\n"
        "22: E* <- Candidate_Pool[1 : K_f]\n"
        "23: RETURN E*")

    # 4.2.2 Algorithm 4.2
    add_subsec_heading(doc, "4.2.2 Algorithm 4.2: Structured Scientific Information Extraction & Benchmark Disambiguation")
    add_p(doc,
        "Scientific literature is saturated with ambiguous, local, or colloquial dataset descriptions (such as 'we evaluated on our retinal set1' "
        "or 'images from local clinic'). Algorithm 4.2 (implemented in backend/agents/research_extractor.py) segments documents into manageable section "
        "groups, extracts structured research entities via the local Qwen LLM, validates evidence quotes verbatim against section text, and applies "
        "the Canonical Benchmark Resolver to map colloquial references to global standard benchmarks.")

    add_p(doc,
        "Algorithm 4.2: Structured Scientific Information Extraction\n"
        "Input: Processed Document Object D = {document_id, title, sections = [s_1, ..., s_m]}\n"
        "Output: Extraction Record JSON containing verified datasets, methods, findings, and limitations\n"
        "1:  Units <- EmptyList()\n"
        "2:  FOR each section s in D.sections DO:\n"
        "3:      IF s.title.lower() in ['references', 'bibliography'] THEN CONTINUE\n"
        "4:      FOR start = 0 to len(s.content) step 4500 DO:\n"
        "5:          Units.append({heading: s.title, text: s.content[start : start + 4500]})\n"
        "6:      END FOR\n"
        "7:  END FOR\n"
        "8:  Groups <- PartitionIntoBoundedGroups(Units, max_chars = 4500)\n"
        "9:  Raw_Extracted <- {datasets: [], methods: [], findings: [], limitations: [], failures: []}\n"
        "10: FOR each group g in Groups DO:\n"
        "11:     prompt <- ConstructExtractionPrompt(D.title, g)\n"
        "12:     response <- LocalLLM.generate(prompt, temperature = 0.1, max_tokens = 3500)\n"
        "13:     parsed <- ParseAndRepairJSON(response)\n"
        "14:     Raw_Extracted.extend(parsed)\n"
        "15: END FOR\n"
        "16: // Strict Verbatim Evidence Validation\n"
        "17: Validated <- ValidateEvidenceQuotes(Raw_Extracted, D.sections, threshold = 0.65)\n"
        "18: // Deduplication\n"
        "19: Deduplicated <- Deduplicate(Validated, key_fields = ('name', 'size'))\n"
        "20: // Canonical Benchmark Disambiguation\n"
        "21: FOR each dataset d in Deduplicated.datasets DO:\n"
        "22:     FOR each benchmark B in KNOWN_BENCHMARKS DO:\n"
        "23:         IF MatchKeys(d.name + d.details, B.keys) THEN:\n"
        "24:             d.canonical_name <- B.canonical_name\n"
        "25:             d.url <- B.url\n"
        "26:             d.sources <- B.sources\n"
        "27:             BREAK\n"
        "28:         END IF\n"
        "29:     END FOR\n"
        "30: END FOR\n"
        "31: WriteToDisk('data/extractions/{document_id}_extraction.json', Deduplicated)\n"
        "32: RETURN Deduplicated")

    # 4.2.3 Algorithm 4.3
    add_subsec_heading(doc, "4.2.3 Algorithm 4.3: Empirical Claim Verification & Citation Fidelity Audit")
    add_p(doc,
        "Algorithm 4.3 (implemented in backend/agents/verifier.py) performs automated empirical fact-checking of research propositions. "
        "It examines retrieved literature passages, checks whether claimed quantitative numbers match published text, evaluates whether qualitative "
        "conclusions are justified, and detects empirical overclaims.")

    add_p(doc,
        "Algorithm 4.3: Empirical Claim Verification & Citation Fidelity Audit\n"
        "Input: User claim string C, Evidence list E = {e_1, ..., e_k}\n"
        "Output: Audit Report {verdict, confidence, summary, rationale, primary_source, fidelity}\n"
        "1:  IF E is empty THEN RETURN {verdict: 'UNRESOLVED', confidence: 0.0, summary: 'No literature evidence found'}\n"
        "2:  evidence_blocks <- [Format(i, e.title, e.section, e.text) for i, e in enumerate(E)]\n"
        "3:  prompt <- ConstructVerificationPrompt(C, evidence_blocks)\n"
        "4:  TRY:\n"
        "5:      response <- LocalLLM.generate(prompt, temperature = 0.1, max_tokens = 800)\n"
        "6:      parsed <- ParseAndRepairJSON(response)\n"
        "7:      verdict <- parsed.verdict.upper()\n"
        "8:      confidence <- Clamp(parsed.confidence, 0.0, 1.0)\n"
        "9:      RETURN BuildReport(verdict, confidence, parsed.summary, parsed.primary_source, parsed.citation_fidelity)\n"
        "10: EXCEPT LLMException:\n"
        "11:     // Deterministic Heuristic Fallback\n"
        "12:     top_text <- E[0].text.lower()\n"
        "13:     claim_nums <- ExtractNumbers(C.lower())\n"
        "14:     evidence_nums <- ExtractNumbers(top_text)\n"
        "15:     is_overclaim <- ContainsAny(C.lower(), ['completely eliminate', '100% accuracy', 'zero error'])\n"
        "16:     IF is_overclaim THEN:\n"
        "17:         RETURN {verdict: 'PARTIALLY_SUPPORTED', confidence: 0.75, summary: 'Overclaim detected relative to literature'}\n"
        "18:     ELSE IF (claim_nums intersect evidence_nums) and KeywordOverlap(C, top_text) >= 2 THEN:\n"
        "19:         RETURN {verdict: 'SUPPORTED', confidence: 0.85, summary: 'Corroborated by primary source'}\n"
        "20:     ELSE:\n"
        "21:         RETURN {verdict: 'UNRESOLVED', confidence: 0.0, summary: 'Insufficient direct empirical evidence'}\n"
        "22:     END IF")

    # 4.2.4 Algorithm 4.4
    add_subsec_heading(doc, "4.2.4 Algorithm 4.4: Literature Gap Detection & Hypothesis Formulation")
    add_p(doc,
        "Algorithm 4.4 (implemented in backend/agents/gap_analyzer.py) synthesizes cross-paper extractions, identifying unaddressed research questions, "
        "untested benchmark combinations, and common failure modes to construct novel, testable research hypotheses.")

    add_p(doc,
        "Algorithm 4.4: Literature Gap Detection & Hypothesis Formulation\n"
        "Input: Research topic T, Paper cohort P = {p_1, ..., p_n}, Extraction cohort X = {x_1, ..., x_n}\n"
        "Output: Structured Gap Report {gaps, hypotheses, experiment_proposals, analyzed_papers}\n"
        "1:  summaries <- [FormatPaperSummary(i, p) for i, p in enumerate(P[:12])]\n"
        "2:  ext_summaries <- [FormatExtraction(x) for x in X[:8]]\n"
        "3:  prompt <- ConstructGapAnalysisPrompt(T, summaries, ext_summaries)\n"
        "4:  response <- LocalLLM.generate(prompt, temperature = 0.2, max_tokens = 3500)\n"
        "5:  report <- ParseAndRepairJSON(response)\n"
        "6:  report.analyzed_papers <- [{index: i, title: p.title, year: p.year, doi: p.doi} for i, p in enumerate(P)]\n"
        "7:  RETURN report")

    # 4.2.5 Algorithm 4.5
    add_subsec_heading(doc, "4.2.5 Algorithm 4.5: Conversational Query Rewriting & Anaphora Resolution")
    add_p(doc,
        "In multi-turn academic consultations, researchers frequently ask context-dependent follow-up questions containing pronouns and ellipsis "
        "(e.g., 'What are their main limitations?' or 'How does it compare on APTOS?'). If passed directly to a retrieval engine, these ambiguous "
        "queries result in catastrophic retrieval failure. Algorithm 4.5 (implemented in AssistantService.rewrite_research_query) analyzes the conversation "
        "history buffer H = {m_1, m_2, ..., m_t} and resolves all pronouns and anaphoric references, producing a self-contained standalone query Q*.")

    add_p(doc,
        "Algorithm 4.5: Conversational Query Rewriting & Anaphora Resolution\n"
        "Input: Latest user message M, Cleaned conversation history H = [h_1, ..., h_k]\n"
        "Output: Standalone rewritten research query Q*\n"
        "1:  IF H is empty THEN RETURN M\n"
        "2:  prev_q <- FindMostRecentUserQuestion(H)\n"
        "3:  IF prev_q is null THEN RETURN M\n"
        "4:  IF NOT IsFollowUpQuery(M) THEN RETURN M  // Fast-path bypass for self-contained queries\n"
        "5:  prompt <- ConstructRewritingPrompt(H, M)\n"
        "6:  TRY:\n"
        "7:      Q_candidate <- LocalLLM.generate(prompt, temperature = 0.0, max_tokens = 180)\n"
        "8:      Q_candidate <- Sanitize(Q_candidate)\n"
        "9:      IF ContainsUnresolvedPronoun(Q_candidate) THEN:\n"
        "10:         RETURN FormatFallback(prev_q, M)\n"
        "11:     ELSE:\n"
        "12:         RETURN Q_candidate\n"
        "13: EXCEPT LLMException:\n"
        "14:     RETURN FormatFallback(prev_q, M)")

    # -------------------------------------------------------------
    # 4.3 Testing Techniques
    # -------------------------------------------------------------
    add_sec_heading(doc, "4.3 Testing Techniques: in context of project work")
    
    add_p(doc,
        "Testing advanced agentic AI architectures requires rigorous validation methodologies that extend far beyond standard functional unit tests. "
        "The ResearchMind verification framework incorporates five distinct testing disciplines:")

    add_p(doc,
        "1. Unit Testing: Validating individual software functions and class methods in complete isolation using pytest. Unit test suites cover "
        "PaperIdentity DOI/arXiv normalization regexes, text chunk boundary calculation, deterministic UUIDv5 generation, cosine similarity math, "
        "and json_repair error recovery.")

    add_p(doc,
        "2. Integration Testing: Verifying synchronous and asynchronous communication across distributed components: FastAPI router endpoints, "
        "Qdrant vector upsert/search calls, Neo4j transactional Cypher commits, and local Qwen LLM chat completion HTTP requests.")

    add_p(doc,
        "3. Information Retrieval (IR) Accuracy Testing: Evaluating retrieval ranking quality across a gold-standard academic evaluation corpus "
        "comprising 50 expert-annotated domain queries. Retrieval quality was quantitatively scored using Normalized Discounted Cumulative Gain (NDCG@K), "
        "Precision@K, and Mean Reciprocal Rank (MRR), formulated as:\n"
        "DCG@K = sum_{i=1}^K [2^{rel_i} - 1] / log_2(i + 1),   NDCG@K = DCG@K / IDCG@K\n"
        "MRR = (1 / |Q|) * sum_{q=1}^{|Q|} (1 / rank_q)")

    add_p(doc,
        "4. Hallucination and Citation Fidelity Testing: Validating that all generated answers, comparison tables, and gap summaries contain verifiable "
        "inline citations [1], [2] matching retrieved chunks, and that zero fictitious DOIs or author names are introduced.")

    add_p(doc,
        "5. System Stress and Concurrency Testing: Simulating multiple concurrent paper ingestion workflows and simultaneous chat requests using "
        "HTTPX and Locust to evaluate GPU VRAM stability, memory leak absence, and database lock management.")

    # -------------------------------------------------------------
    # 4.4 Test Cases Designed for Project Work
    # -------------------------------------------------------------
    add_sec_heading(doc, "4.4 Test Cases designed for the project work")
    
    add_p(doc,
        "Tables 4.2 through 4.5 present the formal test suites executed during the verification phase of the ResearchMind project.")

    ts1_data = [
        ("TC-ING-01", "Verify valid academic PDF download and ingestion from arXiv URL.", "Network connected, valid arXiv ID '2401.09845'", "Invoke auto_ingest.py with arXiv ID", "PDF downloaded, MinerU extracts sections, chunks stored in Qdrant and Neo4j.", "Passed"),
        ("TC-ING-02", "Verify handling of invalid or non-PDF document link.", "Publisher link behind commercial paywall/login gate", "Attempt ingestion on gated DOI link", "System catches access gate, rejects non-PDF gracefully, returns error status 'no_pdf'.", "Passed"),
        ("TC-ING-03", "Verify deterministic UUIDv5 point ID generation in Qdrant.", "Valid chunk ID 'doc123_chunk_0'", "Call QdrantDatabase._point_id(chunk_id)", "Returns identical 32-hex UUIDv5 string across repeated executions; zero collision.", "Passed"),
        ("TC-ING-04", "Verify section-aware text chunking word boundary limits.", "Document containing 4,500-word section", "Invoke chunk_text(window=1000, overlap=150)", "Produces 5 overlapping chunks; no word severed; chunk IDs sequentially numbered.", "Passed"),
    ]
    add_tbl(doc, "Table 4.2: Test Suite 1: PDF Layout Parsing and Automated Ingestion Verification",
            ["Test Case ID", "Test Objective", "Pre-Conditions", "Test Steps / Inputs", "Expected Output / Behavior", "Status"],
            ts1_data, col_widths=[1.0, 1.6, 1.4, 1.4, 1.4, 0.6])

    ts2_data = [
        ("TC-RET-01", "Verify dense vector search returns top-20 candidates.", "Qdrant populated with >500 chunks", "Query: 'diabetic retinopathy graph convolutional networks'", "Qdrant returns exactly 20 candidate points sorted by Cosine similarity descending.", "Passed"),
        ("TC-RET-02", "Verify Neo4j graph context expansion for chunk.", "Neo4j initialized with Paper/Section topology", "Call GraphRetriever.get_chunk_context(chunk_id)", "Returns parent paper title, DOI, section heading, and sibling passage context.", "Passed"),
        ("TC-RET-03", "Verify BM25 lexical re-ranking score fusion.", "Candidate pool of 20 enriched chunks", "Execute hybrid score: 0.70*S_dense + 0.30*S_sparse", "Candidate pool re-ranked; exact keyword matches elevated to top-5 evidence list.", "Passed"),
        ("TC-RET-04", "Verify Neo4j connection failure graceful degradation.", "Neo4j daemon halted temporarily", "Execute answer_query(Q)", "Retrieval continues seamlessly using Qdrant dense vector search; logs warning.", "Passed"),
    ]
    add_tbl(doc, "Table 4.3: Test Suite 2: Hybrid GraphRAG Retrieval Precision and Neighborhood Traversal",
            ["Test Case ID", "Test Objective", "Pre-Conditions", "Test Steps / Inputs", "Expected Output / Behavior", "Status"],
            ts2_data, col_widths=[1.0, 1.6, 1.4, 1.4, 1.4, 0.6])

    ts3_data = [
        ("TC-EXT-01", "Verify structured extraction of datasets, methods, and findings.", "Processed paper JSON exists on disk", "Execute extract_paper(document_id)", "Returns JSON containing validated datasets, methods, metrics, and verbatim quotes.", "Passed"),
        ("TC-EXT-02", "Verify canonical benchmark disambiguation.", "Paper references colloquial 'retinal fundus set1'", "Execute canonicalize_datasets()", "Disambiguates name to 'EyePACS / Kaggle Diabetic Retinopathy Benchmark' with URL.", "Passed"),
        ("TC-EXT-03", "Verify quote-level evidence validation against section text.", "LLM returns extraction with candidate quote", "Execute validate_evidence() against sections", "Discards fabricated quotes (<65% word overlap); retains verified verbatim sentences.", "Passed"),
        ("TC-EXT-04", "Verify cross-paper comparison matrix compilation.", "Selected 4 papers on spiking neural networks", "Call ComparisonAgent.compare_structured()", "Outputs complete markdown table with 5 required columns and inline citations.", "Passed"),
    ]
    add_tbl(doc, "Table 4.4: Test Suite 3: Structured Scientific Profile and Benchmark Metadata Extraction",
            ["Test Case ID", "Test Objective", "Pre-Conditions", "Test Steps / Inputs", "Expected Output / Behavior", "Status"],
            ts3_data, col_widths=[1.0, 1.6, 1.4, 1.4, 1.4, 0.6])

    ts4_data = [
        ("TC-VER-01", "Verify true positive claim supported by primary literature.", "Indexed paper reports 94.2% AUC on EyePACS", "Claim: 'GNN model achieves 94.2% AUC on EyePACS'", "Verdict: SUPPORTED, Confidence: >= 0.85, Primary source quotation extracted.", "Passed"),
        ("TC-VER-02", "Verify detection of empirical overclaim.", "Indexed paper reports 88% accuracy with trade-offs", "Claim: 'Model completely eliminates all diagnosis errors'", "Verdict: PARTIALLY_SUPPORTED / OVERCLAIM, Confidence: 0.75 - 0.88, Explains error.", "Passed"),
        ("TC-VER-03", "Verify contradiction of false scientific statement.", "Indexed paper states ResNet-18 outperforms AlexNet", "Claim: 'AlexNet outperforms ResNet-18 by 15%'", "Verdict: CONTRADICTED, Confidence: >= 0.85, Highlights contradictory passage.", "Passed"),
        ("TC-VER-04", "Verify unresolved status for non-indexed claim.", "Claim discusses novel organic chemistry theorem", "Submit non-indexed claim to verifier", "Verdict: UNRESOLVED, Confidence: 0.0, Suggests expanding corpus via Paper Explorer.", "Passed"),
    ]
    add_tbl(doc, "Table 4.5: Test Suite 4: Empirical Citation Fidelity and Multi-Class Claim Verification",
            ["Test Case ID", "Test Objective", "Pre-Conditions", "Test Steps / Inputs", "Expected Output / Behavior", "Status"],
            ts4_data, col_widths=[1.0, 1.6, 1.4, 1.4, 1.4, 0.6])

print("Chapter 4 module loaded.")
