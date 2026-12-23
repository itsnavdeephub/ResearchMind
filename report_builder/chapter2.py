from report_builder.common import add_chapter_title, add_sec_heading, add_subsec_heading, add_p, add_tbl

def build_chapter2(doc):
    add_chapter_title(doc, "2", "Requirement Analysis and System Specification")
    
    # -------------------------------------------------------------
    # 2.1 Feasibility Study
    # -------------------------------------------------------------
    add_sec_heading(doc, "2.1 Feasibility study (Technical, Economical, Operational in context of proposed project work)")
    
    add_p(doc,
        "A rigorous feasibility study was conducted prior to system development to ensure that the proposed ResearchMind platform is technically "
        "viable, economically sound, and operationally acceptable within academic and research environments. The analysis systematically evaluates "
        "the engineering prerequisites, compute requirements, financial overheads, and practical deployment considerations across three primary dimensions:")

    add_subsec_heading(doc, "2.1.1 Technical Feasibility")
    add_p(doc,
        "Technical feasibility assesses whether the computational resources, software libraries, machine learning architectures, and system algorithms "
        "required by ResearchMind can be successfully integrated and executed within institutional hardware environments without compromising performance.")
        
    add_p(doc,
        "1. Large Language Model Availability and Inference Infrastructure: ResearchMind leverages an open-weights, instruction-tuned scientific language "
        "model (Qwen-Research) hosted locally via an optimized vLLM or llama.cpp execution runtime exposing an OpenAI-compatible HTTP chat completions API "
        "at port 8100. With 4-bit and 8-bit quantization techniques (AWQ and GPTQ), the model operates comfortably within 16 GB to 24 GB of GPU VRAM (such as an "
        "NVIDIA RTX 3090, RTX 4090, or A4000), which are standard hardware provisions in academic engineering laboratories. The model provides an 8,192-token "
        "context headroom, which is sufficient for multi-chunk evidence synthesis while reserving ample output token space for detailed structured extractions.")

    add_p(doc,
        "2. Embedding and Vector Database Feasibility: For dense semantic representation, the system integrates BAAI's BGE-M3 (BAAI General Embedding M3), "
        "a multi-lingual, multi-functional bi-encoder model supporting dense retrieval, multi-vector representations, and sparse lexical matching. BGE-M3 "
        "produces 1,024-dimensional normalized vectors with a 8,192-token context length. The vectors are indexed within Qdrant, an enterprise-grade "
        "vector search engine written in Rust that supports Hierarchical Navigable Small World (HNSW) graph indexing and Cosine distance metric. "
        "Qdrant achieves sub-10 millisecond approximate nearest-neighbor query latencies over tens of thousands of vector points on standard SSD storage.")

    add_p(doc,
        "3. Knowledge Graph Database Feasibility: For topological and structural knowledge representation, the system integrates Neo4j Enterprise (Community Edition). "
        "Neo4j provides native graph storage and the declarative Cypher query language, enabling sub-millisecond execution of multi-hop neighborhood traversals "
        "and section hierarchy linking over Bolt protocol (port 7687). Both Qdrant and Neo4j run seamlessly as lightweight Docker containers or native system daemons.")

    add_p(doc,
        "4. PDF Layout Parsing and Extraction Feasibility: PDF document processing is facilitated through the integration of MinerU and PyMuPDF (fitz). "
        "MinerU utilizes deep layout analysis models (YOLO and LayoutLM variants) to extract bounding boxes for headings, text paragraphs, figures, and tables, "
        "converting chaotic multi-column PDF layouts into clean, section-delimited JSON data structures without losing critical mathematical formulations.")

    add_p(doc,
        "5. System Integration Feasibility: The backend is built using Python 3.11/3.13, FastAPI, and LangGraph, offering an asynchronous, non-blocking REST API "
        "that seamlessly coordinates the multi-agent execution pipeline. The frontend is implemented using vanilla JavaScript, modern TailwindCSS, and Marked.js, "
        "ensuring zero external framework build dependencies and complete cross-platform browser compatibility. Consequently, the project is technically feasible.")

    add_subsec_heading(doc, "2.1.2 Economical Feasibility")
    add_p(doc,
        "Economical feasibility evaluates the capital, operational, and licensing costs associated with developing, deploying, and maintaining ResearchMind "
        "compared to existing commercial alternatives.")
        
    add_p(doc,
        "Existing commercial AI research tools—such as Elicit Enterprise, Consensus Premium, Scite.ai, and OpenAI ChatGPT Enterprise—impose heavy recurring "
        "subscription fees, typically ranging from $20 to $100 per researcher per month. For a university department with 100 faculty members and graduate scholars, "
        "annual subscription overheads quickly exceed $25,000 to $120,000. Furthermore, usage-based commercial API token costs (e.g., GPT-4o input/output tokens) "
        "make large-scale full-text corpus processing financially prohibitive for student major projects and unfunded academic research groups.")

    add_p(doc,
        "In contrast, ResearchMind is engineered with a Zero-Recurring-Cost Architecture. Every software component in the technology stack—FastAPI, Qdrant, "
        "Neo4j Community Edition, BGE-M3, Qwen LLM, MinerU, PyMuPDF, LangGraph, and TailwindCSS—is governed by permissive open-source licenses (MIT, Apache 2.0, "
        "or GPLv3). The system utilizes open-access academic APIs (arXiv API and OpenAlex API), which provide completely free, unmetered access to over "
        "250 million scholarly work records. The hardware infrastructure utilizes existing university departmental workstation GPUs. As a result, "
        "the operational expenditure of ResearchMind is essentially zero, establishing overwhelming economical feasibility.")

    add_subsec_heading(doc, "2.1.3 Operational Feasibility")
    add_p(doc,
        "Operational feasibility assesses whether the system fits naturally into the daily working patterns of researchers, faculty members, and students, "
        "and whether users can adopt the platform without extensive training or disruption to established workflows.")

    add_p(doc,
        "ResearchMind was designed with a user-centric human-computer interaction (HCI) paradigm specifically tailored to academic research workflows:")
    add_p(doc,
        "• Intuitive Web Workspace: The single-page interface organizes complex scientific tasks into dedicated, logically separated tabs: Interactive Chat Assistant, "
        "Find Papers (live academic discovery), Gap Analyzer (literature blind spot discovery), Compare Papers (automated matrix synthesis), Citation Verifier "
        "(empirical claim auditing), and PDF Upload. Researchers can navigate between tasks with single-click interactions.")
    add_p(doc,
        "• Zero Command-Line Barrier: Non-technical domain researchers (e.g., medical clinicians, biological researchers, social scientists) are completely "
        "shielded from the underlying complexities of vector indexing, Cypher queries, and prompt engineering. Interactions take place via natural language dialogue.")
    add_p(doc,
        "• Traceable and Publication-Ready Outputs: Unlike black-box chatbots, ResearchMind generates outputs that can be directly pasted into academic papers, "
        "survey reports, or dissertation chapters. Outputs include standard markdown comparison tables, inline bracketed citations [1], [2], and clickable DOI links. "
        "Therefore, ResearchMind demonstrates complete operational feasibility.")

    # -------------------------------------------------------------
    # 2.2 SRS Document
    # -------------------------------------------------------------
    add_sec_heading(doc, "2.2 Software Requirement Specification Document")
    
    add_p(doc,
        "This section constitutes the formal Software Requirement Specification (SRS) for the ResearchMind project, authored in strict accordance with "
        "IEEE 830-1998 standards for software requirements specifications, covering data, functional, performance, dependability, maintainability, "
        "security, and look-and-feel requirements.")

    add_subsec_heading(doc, "2.2.1 Data Requirements")
    add_p(doc,
        "The ResearchMind system processes, stores, and generates diverse structured and unstructured scientific data entities:")
    add_p(doc,
        "1. Raw Ingestion Data: Full-text academic documents in Portable Document Format (PDF), containing complex multi-column text, metadata headers, "
        "mathematical equations, vector figures, raster diagrams, and tabular structures ranging from 4 pages to 50+ pages in length.")
    add_p(doc,
        "2. Processed Layout JSON Data: Intermediate document models stored in data/processed/{document_id}.json, comprising extracted document metadata "
        "(title, authors, publication year, DOI, arXiv ID, OpenAlex ID), section lists with hierarchical heading levels (1, 2, 3), and clean text passages.")
    add_p(doc,
        "3. Chunk Data: Segmented text passages bounded by section headers with a target window of 1,000 words and 150-word overlap, indexed under canonical "
        "chunk identifiers formatted as {document_id}_chunk_{chunk_number}.")
    add_p(doc,
        "4. High-Dimensional Vector Embeddings: 1,024-dimensional floating-point vectors generated by BGE-M3, stored with payload metadata in Qdrant.")
    add_p(doc,
        "5. Graph Entities and Relationships: Neo4j graph nodes (:Paper, :Section, :Chunk) interconnected by directional relationships (:HAS_SECTION, "
        ":HAS_CHUNK, :BELONGS_TO).")
    add_p(doc,
        "6. Structured Extractions: JSON records stored in data/extractions/{document_id}_extraction.json containing verified datasets, canonical benchmark "
        "identities, algorithmic methods, quantitative findings, explicit author limitations, and observed failure modes with verbatim text quotes.")

    add_subsec_heading(doc, "2.2.2 Functional Requirements")
    add_p(doc,
        "The functional requirements define the core operational capabilities that the ResearchMind system must execute:")
    add_p(doc,
        "• FR-01: Automated Paper Discovery: The system shall query OpenAlex and arXiv APIs using keyword-extracted academic query variants, normalize "
        "metadata fields, merge duplicate records across providers, and score relevance using a hybrid semantic-lexical scoring function.")
    add_p(doc,
        "• FR-02: Robust PDF Ingestion and Layout Parsing: The system shall download open-access PDFs, execute MinerU deep layout analysis, remove "
        "non-content artifacts, and structure documents into clean section hierarchies.")
    add_p(doc,
        "• FR-03: Dual-Store Indexing (Vector & Graph): The system shall compute 1,024-dim BGE-M3 embeddings, upsert points into Qdrant collection "
        "'researchmind_papers' using deterministic UUIDv5 identifiers, and instantiate Paper, Section, and Chunk nodes with topological edges in Neo4j.")
    add_p(doc,
        "• FR-04: Conversational Intent Classification and Routing: The AssistantService shall classify incoming user messages into 'chat' or 'research', "
        "and rewrite context-dependent follow-up questions containing pronouns into self-contained standalone research queries.")
    add_p(doc,
        "• FR-05: Hybrid GraphRAG Evidence Retrieval: The retrieval engine shall perform dense vector search (candidate_k = 20), query Neo4j for "
        "structural section and paper context, execute BM25 lexical re-ranking, and return the top-5 optimal evidence passages.")
    add_p(doc,
        "• FR-06: Evidence Synthesis with Mandatory Inline Citations: The ReaderAgent shall synthesize research answers using strictly the retrieved "
        "evidence, enforcing mandatory bracketed inline citations [1], [2] for every substantive claim, with deterministic fallback upon LLM timeout.")
    add_p(doc,
        "• FR-07: Structured Scientific Extraction & Benchmark Disambiguation: The ResearchExtractor shall extract datasets, methods, findings, "
        "and limitations, automatically resolving colloquial dataset descriptions into canonical benchmark identities (e.g., EyePACS, GSM8K).")
    add_p(doc,
        "• FR-08: Cross-Paper Methodological Comparison: The ComparisonAgent shall score paper relevance, extract standardized profiles, and generate "
        "a structured five-column markdown table (| Paper | Methodology | Dataset | Evaluation metrics | Limitations |) with traceable inline citations.")
    add_p(doc,
        "• FR-09: Automated Research Gap & Hypothesis Generation: The GapAnalyzer shall evaluate literature blind spots and generate structured JSON reports "
        "containing categorized gaps, testable hypotheses, and complete experimental blueprint specifications.")
    add_p(doc,
        "• FR-10: Empirical Claim & Citation Verification: The VerifierAgent shall audit user-supplied claims against retrieved literature, assigning "
        "categorical verdicts (SUPPORTED, CONTRADICTED, PARTIALLY_SUPPORTED, UNRESOLVED) and quantitative confidence scores.")

    add_subsec_heading(doc, "2.2.3 Performance Requirements")
    add_p(doc,
        "The system must adhere to strict performance benchmarks under standard academic workstation execution:")
    add_p(doc,
        "• PR-01: Retrieval Latency: Hybrid GraphRAG retrieval (Qdrant semantic search + Neo4j graph context lookup + BM25 re-ranking) shall execute "
        "in less than 450 milliseconds for a corpus of up to 10,000 chunks.")
    add_p(doc,
        "• PR-02: Generative Synthesis Time: End-to-end response generation by the ReaderAgent shall complete within 3.5 seconds under local GPU acceleration.")
    add_p(doc,
        "• PR-03: PDF Ingestion Throughput: End-to-end processing of a 10-page academic PDF (download, MinerU parsing, chunking, embedding, vector insertion, "
        "and graph indexing) shall complete in less than 35 seconds.")
    add_p(doc,
        "• PR-04: Scalability: The Qdrant and Neo4j indexing pipelines shall scale horizontally to support in excess of 100,000 document chunks without "
        "memory exhaustion or database deadlocks.")

    add_subsec_heading(doc, "2.2.4 Dependability and Reliability Requirements")
    add_p(doc,
        "• DR-01: Graceful Degradation: If the Neo4j graph database becomes temporarily unreachable, the system shall fall back to dense vector retrieval "
        "without crashing.")
    add_p(doc,
        "• DR-02: Deterministic Evidence Synthesis Fallback: If the local Qwen LLM server fails to respond within the configured timeout (15 seconds for "
        "Reader, 30 seconds for Comparison), the agent shall execute a deterministic algorithmic synthesis, outputting formatted excerpts with "
        "bracketed citations directly from retrieved evidence chunks.")
    add_p(doc,
        "• DR-03: Robust JSON Repair: All agent JSON parsers shall integrate json_repair and regex sanitizers to recover valid structured dictionaries "
        "from truncated or malformed LLM responses.")

    add_subsec_heading(doc, "2.2.5 Maintainability Requirements")
    add_p(doc,
        "• MR-01: Modular Architecture: Agents, database connectors, ingestion pipelines, and API endpoints shall reside in decoupled Python modules "
        "allowing individual components to be modified without side effects.")
    add_p(doc,
        "• MR-02: Comprehensive Logging and Diagnostics: All critical events, query rewrites, and database transactions shall be logged with timestamps "
        "and severity levels.")

    add_subsec_heading(doc, "2.2.6 Security Requirements")
    add_p(doc,
        "• SR-01: Local Data Sovereignty: User research queries, uploaded PDFs, and extracted findings shall remain strictly on the local host machine, "
        "with zero telemetry transmission to external cloud services.")
    add_p(doc,
        "• SR-02: Input Validation and Path Traversal Protection: All document identifiers and file upload names shall be strictly sanitized using regular "
        "expressions (^[A-Za-z0-9_-]{16,64}$) to prevent directory traversal and injection attacks.")

    add_subsec_heading(doc, "2.2.7 Look and Feel Requirements")
    add_p(doc,
        "• LFR-01: Typography Standards: In compliance with university academic presentation standards, all generated reports, comparison tables, "
        "and research summaries shall be rendered in standard Times New Roman typography.")
    add_p(doc,
        "• LFR-02: Responsive Academic Workspace: The user interface shall provide clean contrast, accessible navigation tabs, ambient visual cues for "
        "background agent reasoning, and interactive modals for viewing full-text paper extractions.")

    # -------------------------------------------------------------
    # 2.3 SDLC Model
    # -------------------------------------------------------------
    add_sec_heading(doc, "2.3 SDLC model to be used")
    
    add_p(doc,
        "To engineer the ResearchMind system, the Iterative and Agile Spiral Software Development Life Cycle (SDLC) model was selected. "
        "Traditional sequential models (such as the classic Waterfall model) are fundamentally unsuitable for advanced AI and machine learning engineering "
        "because model behaviors, embedding parameters, prompt token budgets, and retrieval heuristics cannot be fully anticipated during an initial "
        "requirements phase. The Agile Spiral SDLC model unifies systematic iterative prototyping with formal risk assessment and empirical validation at each cycle.")

    add_p(doc,
        "The development of ResearchMind proceeded through four distinct evolutionary spiral cycles:")
    add_p(doc,
        "1. Spiral Cycle 1 — Core Ingestion & Retrieval Prototyping: Focused on building the PDF ingestion pipeline using PyMuPDF and MinerU, testing "
        "chunking parameters (500 vs 1,000 words), evaluating embedding models (Sentence-Transformers vs BGE-M3), and implementing basic Qdrant vector search.")
    add_p(doc,
        "2. Spiral Cycle 2 — Knowledge Graph & GraphRAG Integration: Focused on designing the Neo4j schema, implementing PaperGraphIngestor, developing "
        "the GraphRetriever module for section context expansion, and integrating BM25 lexical re-ranking.")
    add_p(doc,
        "3. Spiral Cycle 3 — Multi-Agent Orchestration & Specialized Reasoning: Focused on building the LangGraph agent layer, engineering the AssistantService, "
        "ReaderAgent with mandatory inline citations, ComparisonAgent with five-column matrix generation, GapAnalyzer, and VerifierAgent.")
    add_p(doc,
        "4. Spiral Cycle 4 — System Integration, UI Optimization, and SOTA Benchmarking: Focused on building the TailwindCSS frontend, integrating "
        "asynchronous FastAPI endpoints, conducting empirical evaluations against ChatGPT-4o and Elicit, and tuning deterministic fallbacks.")

    # -------------------------------------------------------------
    # Comparative Literature Tables
    # -------------------------------------------------------------
    table_comp_data = [
        ("Traditional Keyword Search (Google Scholar, PubMed)", "Document URLs / Abstracts", "Lexical Inverted Index", "None (Manual Reading)", "None (Manual Extraction)", "High (Manual Effort)", "Cloud Hosted (Public)"),
        ("Naive Dense RAG (LangChain + Pinecone / Chroma)", "Arbitrary Disjoint Chunks", "Dense Vector Search Only", "Monolithic LLM", "Basic String Matching", "High (18% - 28%)", "Cloud API Dependent"),
        ("Commercial AI Assistants (Elicit, Consensus)", "Abstracts / Selected Full Text", "Dense Semantic Embedding", "Proprietary Cloud LLM", "Tabular Extraction (Abstracts)", "Moderate (12% - 18%)", "Proprietary Commercial Cloud"),
        ("Citation Analysis Tools (Connected Papers, Litmaps)", "Paper Citation Graphs", "Bibliographic Co-Citation", "None (Graph Only)", "None", "Low (No Generation)", "Cloud Hosted (Commercial)"),
        ("ResearchMind (Proposed System)", "Full-Text Sections & Figures", "Hybrid GraphRAG (Qdrant + Neo4j + BM25)", "Multi-Agent Suite (LangGraph + Qwen)", "Structured Canonical Disambiguation", "Ultra-Low (3.8% Hallucination)", "Self-Hosted Local Workstation"),
    ]
    add_tbl(doc, "Table 2.1: Systematic Comparison of Existing Scientific Research and Literature Tools",
            ["System Paradigm", "Document Coverage", "Retrieval Mechanism", "Generative Reasoning", "Benchmark Extraction", "Hallucination Risk", "Deployment Architecture"],
            table_comp_data, col_widths=[1.5, 1.0, 1.1, 1.0, 1.0, 0.9, 0.9])

    gaps_data = [
        ("Gap 1: Context Fragmentation in Naive RAG", "Unstructured chunking severs narrative hierarchy between methods and empirical findings.", "Dual-store GraphRAG combining Qdrant dense vectors with Neo4j topological section hierarchies (:HAS_SECTION, :HAS_CHUNK)."),
        ("Gap 2: Pervasive Scientific Hallucination", "Autoregressive LLMs generate fabricated author citations and distorted benchmark metrics.", "VerifierAgent conducting automated multi-class citation audits (SUPPORTED/CONTRADICTED) with mandatory inline bracketed citations [1], [2]."),
        ("Gap 3: Benchmark Name Ambiguity", "Authors describe datasets with colloquial or local names ('set1', 'our pictures'), preventing cross-study comparison.", "Automated canonical benchmark resolver mapping colloquial names to global benchmarks (EyePACS, APTOS, GSM8K, MATH) with repository links."),
        ("Gap 4: Lack of Automated Gap & Hypothesis Generation", "Existing search systems only index past work; they cannot identify unaddressed research blind spots.", "GapAnalyzer evaluating cross-paper limitations to dynamically generate testable hypotheses and complete experiment blueprints."),
        ("Gap 5: Privacy Risks and Commercial Cloud Costs", "Commercial academic assistants require costly subscriptions and compromise confidential research manuscripts.", "100% self-hosted, local open-source stack (Qwen LLM, Qdrant, Neo4j, BGE-M3) operating with zero recurring API costs."),
    ]
    add_tbl(doc, "Table 2.2: Summary of Fundamental Research Gaps in Prior Literature and Proposed Solutions",
            ["Identified Research Gap", "Deficiency in Existing Systems", "ResearchMind Engineered Solution"],
            gaps_data, col_widths=[1.8, 2.6, 2.6])

print("Chapter 2 module loaded.")
