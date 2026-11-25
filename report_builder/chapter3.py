from report_builder.common import (
    add_chapter_title, add_sec_heading, add_subsec_heading, add_subsubsec_heading, 
    add_p, add_fig, add_tbl
)

def build_chapter3(doc):
    add_chapter_title(doc, "3", "System Design")
    
    # -------------------------------------------------------------
    # 3.1 Design Approach
    # -------------------------------------------------------------
    add_sec_heading(doc, "3.1 Design Approach (Function oriented or Object oriented)")
    
    add_p(doc,
        "System design represents the critical architectural bridge between requirement specifications and concrete algorithmic implementation. "
        "For the ResearchMind platform, an Object-Oriented Design (OOD) approach augmented with an Agentic Micro-Service Architectural Pattern "
        "was adopted in preference to a traditional Function-Oriented Design (FOD) approach. While function-oriented paradigms decompose systems into "
        "top-down functional subroutines passing global data structures, modern AI intelligence platforms require modular encapsulation, state "
        "isolation, dynamic polymorphism, and clear domain separation across heterogeneous subsystems.")

    add_p(doc,
        "The selection of the Object-Oriented and Agentic Design paradigm is justified by four fundamental engineering requirements:")
    add_p(doc,
        "1. Encapsulation of Agent State and Cognitive Behavior: In ResearchMind, each specialized agent—such as the ReaderAgent, PlannerAgent, "
        "ComparisonAgent, GapAnalyzer, and VerifierAgent—encapsulates its own distinct system prompts, token budget ceilings, temperature hyperparameters, "
        "API communication channels, and deterministic fallback heuristics. Modeling these cognitive entities as discrete Python classes inheriting "
        "common interface contracts ensures that modifications to an individual agent's prompting logic do not impact sibling agents.")

    add_p(doc,
        "2. Abstraction of Heterogeneous Data Stores: The platform interacts concurrently with two fundamentally disparate database paradigms: "
        "a high-dimensional vector search engine (Qdrant) and an ACID-compliant property graph database (Neo4j). Through object-oriented abstraction "
        "classes (QdrantDatabase and Neo4jDatabase), the underlying database connection pooling, session lifecycles, transactional retries, and "
        "query syntaxes are cleanly decoupled from the retrieval algorithms. Higher-level services call standardized methods such as search() "
        "and retrieve() without exposure to low-level socket or Cypher management.")

    add_p(doc,
        "3. Decoupling and Maintainability: As research paper processing involves multiple independent stages (discovery, downloading, layout parsing, "
        "chunking, vectorization, graph instantiation, and extraction), object-oriented modularity enables independent unit testing and maintenance "
        "of each component. For example, the PaperDiscovery module can be upgraded to support additional academic providers (such as Semantic Scholar or "
        "PubMed APIs) without modifying the downstream AutomaticIngestion pipeline.")

    # -------------------------------------------------------------
    # 3.2 Detail Design
    # -------------------------------------------------------------
    add_sec_heading(doc, "3.2 Detail Design")
    
    add_p(doc,
        "The detailed design of ResearchMind provides a comprehensive blueprint of the system's operational architecture, data modeling, inter-component "
        "message passing, process workflows, and deployment topology, utilizing standard structured analysis and object-oriented modeling tools.")

    # 3.2.1 Block Diagram
    add_subsec_heading(doc, "3.2.1 System Block Diagram and Information Flow Architecture")
    add_p(doc,
        "The overall physical and logical organization of the ResearchMind platform is presented in the System Block Diagram in Figure 3.1. "
        "The block diagram illustrates the end-to-end data processing lifecycle across the ingestion, storage, retrieval, agent orchestration, "
        "and user interface subsystems.")

    add_fig(doc, "fig3_1_system_block_diagram.png", 
            "Figure 3.1: Detailed System Block Diagram and Information Flow Architecture", width_inches=6.2)

    add_p(doc,
        "As depicted in Figure 3.1, raw academic papers enter the system either via the automated Discovery Engine (fetching metadata and PDFs from "
        "arXiv and OpenAlex) or via direct user PDF upload through the web client. The Ingestion Pipeline coordinates MinerU layout parsing and "
        "hierarchical text chunking. Extracted text passages are routed in parallel to the BGE-M3 Embedding Engine (which writes 1,024-dim vectors to Qdrant) "
        "and the PaperGraphIngestor (which constructs topological Paper, Section, and Chunk nodes in Neo4j). When a researcher issues a query, the FastAPI "
        "backend coordinates the GraphRAG Engine, retrieving vector candidates and traversing graph neighborhoods before delegating synthesis to the "
        "specialized agent suite backed by the local Qwen LLM.")

    # 3.2.2 UML Use Case Diagram
    add_subsec_heading(doc, "3.2.2 UML Use Case Diagram and Actor Specifications")
    add_p(doc,
        "The UML Use Case Diagram in Figure 3.2 illustrates the functional interactions between the primary external actor (the Academic Researcher) "
        "and secondary backend system actors (the Local LLM Inference Engine and Storage Subsystems).")

    add_fig(doc, "fig3_2_use_case_diagram.png", 
            "Figure 3.2: UML Use Case Diagram Illustrating Academic Researcher and Service Interactions", width_inches=6.0)

    add_p(doc,
        "The Use Case model defines seven primary operational use cases:")
    add_p(doc,
        "1. Search & Ingest Research Papers: The researcher inputs academic keywords, queries external repositories, inspects normalized paper metadata, "
        "and triggers end-to-end processing.")
    add_p(doc,
        "2. Synthesize Literature with GraphRAG: The researcher engages in multi-turn natural language dialogue, receiving evidence-grounded research answers "
        "containing verified inline numerical citations.")
    add_p(doc,
        "3. Extract Empirical Datasets & Methods: The system executes structured extraction over selected processed papers, identifying canonical benchmark "
        "identities, architectures, quantitative results, and verbatim supporting evidence.")
    add_p(doc,
        "4. Generate Cross-Paper Matrix: The researcher requests methodological comparisons across selected or topic-matched papers, generating a publication-grade "
        "five-column comparative matrix.")
    add_p(doc,
        "5. Detect Literature Gaps & Hypotheses: The system evaluates cross-paper limitations and discrepancies to uncover unaddressed research gaps and "
        "formulate falsifiable scientific hypotheses.")
    add_p(doc,
        "6. Verify Empirical Citations & Claims: The researcher submits an empirical claim, receiving a structured audit report detailing veracity verdict, "
        "confidence score, primary source quotations, and miscitation analysis.")
    add_p(doc,
        "7. Export Comprehensive Research Report: The researcher exports synthesized literature reviews and comparative tables into standardized docx/markdown format.")

    # 3.2.3 UML Class Diagram
    add_subsec_heading(doc, "3.2.3 UML Class Diagram and Software Entity Specifications")
    add_p(doc,
        "The UML Class Diagram in Figure 3.3 models the core software classes, their private attributes, public methods, and inter-class associations.")

    add_fig(doc, "fig3_3_class_diagram.png", 
            "Figure 3.3: UML Class Diagram Depicting Agent Hierarchy, Data Access, and Pipeline Entities", width_inches=6.2)

    add_p(doc,
        "The Class Diagram highlights the central coordinating role of AssistantService, which maintains a reference to the ResearchPipeline and delegates "
        "specialized cognitive tasks to ReaderAgent, PlannerAgent, ComparisonAgent, GapAnalyzer, and VerifierAgent. The ResearchPipeline encapsulates "
        "the QdrantDatabase, Neo4jDatabase, and BGEEmbedder classes, ensuring strict separation between agent synthesis logic and retrieval mechanics. "
        "Table 3.1 specifies the operational parameters and token budgets of the multi-agent suite.")

    agents_table_data = [
        ("AssistantService", "Intent Classification & Query Rewriting", "Rewrites conversational follow-up questions containing pronouns into standalone queries; classifies chat vs research.", "T=0.0 / 120 max tokens", "Fallback to raw query + previous topic context"),
        ("PlannerAgent", "Query-Specific Research Decomposition", "Analyzes retrieved evidence to construct 3-5 concrete, grounded research validation steps.", "T=0.2 / 300 max tokens", "Deterministic 4-step canonical research plan"),
        ("ReaderAgent", "Evidence Synthesis & Citation Grounding", "Synthesizes multi-chunk evidence into comprehensive technical answers with mandatory inline citations [1], [2].", "T=0.2 / 2,500 max tokens", "Deterministic structured evidence synthesis with chunk titles"),
        ("ComparisonAgent", "Cross-Paper Methodological Benchmarking", "Extracts standardized profiles across multiple papers and outputs five-column markdown comparative tables.", "T=0.2 / 3,500 max tokens", "Deterministic markdown table generation from extraction JSON"),
        ("GapAnalyzer", "Literature Blind Spot & Hypothesis Discovery", "Synthesizes cross-paper limitations and failures to detect gaps and propose testable experimental blueprints.", "T=0.2 / 3,500 max tokens", "Heuristic extraction + json_repair error recovery"),
        ("VerifierAgent", "Empirical Claim & Citation Fidelity Audit", "Evaluates scientific claims against literature evidence, assigning SUPPORTED/CONTRADICTED verdicts and confidence scores.", "T=0.1 / 800 max tokens", "Strict UNRESOLVED return or deterministic heuristic meter"),
    ]
    add_tbl(doc, "Table 3.1: Specifications of Multi-Agent Roles, Responsibilities, and Execution Headrooms",
            ["Agent Name", "Primary Cognitive Role", "Core Operational Responsibilities", "Prompt Hyperparameters", "Deterministic Fallback Heuristic"],
            agents_table_data, col_widths=[1.2, 1.4, 2.0, 1.0, 1.4])

    # 3.2.4 UML Sequence Diagram
    add_subsec_heading(doc, "3.2.4 UML Sequence Diagrams and Synchronous Message Passing")
    add_p(doc,
        "The UML Sequence Diagram in Figure 3.4 captures the chronological execution trace and synchronous message passing that occurs when a researcher "
        "submits an empirical inquiry to the ResearchMind platform.")

    add_fig(doc, "fig3_4_sequence_diagram.png", 
            "Figure 3.4: UML Sequence Diagram Illustrating End-to-End Query Execution and Verification Flow", width_inches=6.0)

    add_p(doc,
        "As detailed in Figure 3.4, the invocation sequence comprises twelve discrete operations: (1) The client issues an HTTP POST request to "
        "/api/assistant/chat; (2) AssistantService calls the local Qwen LLM to classify user intent; (3) The classifier returns 'research'; "
        "(4) AssistantService rewrites any ambiguous pronouns and invokes ResearchPipeline.answer_query(); (5) ResearchPipeline triggers parallel dense "
        "vector search on Qdrant and neighborhood graph expansion on Neo4j; (6) Dual data stores return top candidate chunks and hierarchical section contexts; "
        "(7) Candidate passages are formatted into an evidence block and dispatched to ReaderAgent; (8) ReaderAgent generates a cited response; "
        "(9) The generated response and evidence are passed to VerifierAgent for claim auditing; (10) VerifierAgent returns a support score and verification verdict; "
        "(11) The packaged response containing answer text, source metadata, execution plan, and verification checks is returned; and (12) The web UI renders "
        "the response with interactive citation pills.")

    # 3.2.5 UML Activity Diagram
    add_subsec_heading(doc, "3.2.5 UML Activity Diagram for End-to-End Paper Ingestion")
    add_p(doc,
        "The UML Activity Diagram in Figure 3.5 models the complex, stateful control flow executed by the AutomaticIngestion subsystem during document onboarding.")

    add_fig(doc, "fig3_5_activity_diagram.png", 
            "Figure 3.5: UML Activity Diagram for Academic PDF Ingestion, Layout Parsing, and Dual Indexing", width_inches=5.8)

    add_p(doc,
        "The activity flow begins with input paper discovery from arXiv/OpenAlex or local upload. The PDF is downloaded and validated. "
        "MinerU performs deep document layout analysis, identifying headers, paragraphs, and tables. Text is segmented by the Chunker into "
        "1,000-word windows with 150-word overlap. The BGE-M3 model generates 1,024-dim dense embeddings. A fork operation then initiates parallel "
        "dual storage: the QdrantDatabase inserts vector points with metadata payloads, while the PaperGraphIngestor executes transactional Cypher queries "
        "to construct Paper, Section, and Chunk nodes with structural relationships in Neo4j. The parallel branches join at a terminal verification state, "
        "confirming that chunk counts match across both storage engines.")

    # 3.2.6 UML State Machine Diagram
    add_subsec_heading(doc, "3.2.6 UML State Machine Diagram for Empirical Verification")
    add_p(doc,
        "The UML State Machine Diagram in Figure 3.6 illustrates the discrete state transitions an empirical scientific claim undergoes during automated verification.")

    add_fig(doc, "fig3_6_state_diagram.png", 
            "Figure 3.6: UML State Machine Diagram Depicting Empirical Claim Lifecycle and Audit Transitions", width_inches=6.0)

    add_p(doc,
        "A claim enters the system in an unverified state ('Claim Submitted'). Upon passage retrieval, it transitions to 'Evidence Retrieved'. "
        "The VerifierAgent analyzes semantic and quantitative alignment, transitioning the claim into one of four mutually exclusive terminal states: "
        "'SUPPORTED' (when confidence >= 0.85 and quantitative numbers match verbatim); 'PARTIALLY_SUPPORTED / OVERCLAIM' (when the qualitative method is valid "
        "but reported metrics exaggerate published results or omit documented trade-offs); 'CONTRADICTED' (when retrieved evidence directly refutes the claim); "
        "or 'UNRESOLVED' (when indexed literature lacks sufficient empirical data to substantiate or refute the proposition).")

    # 3.2.7 Communication Diagrams
    add_subsec_heading(doc, "3.2.7 Communication Diagrams and Agent Collaboration Topology")
    add_p(doc,
        "In contrast to sequence diagrams that emphasize temporal ordering, Communication Diagrams emphasize the structural relationships and message "
        "collaboration paths connecting runtime software instances. In ResearchMind, runtime communication follows a Star-and-Pipeline Hybrid Topology:")
    add_p(doc,
        "• Hub Instance (AssistantService): Acts as the central communication router receiving external HTTP client requests, coordinating conversation "
        "history buffers, and dispatching tasks to downstream agents based on intent.")
    add_p(doc,
        "• Retrieval Pipeline Instances: ResearchPipeline communicates over TCP sockets with QdrantClient (port 6333) and Neo4j Driver (port 7687) using "
        "connection pools. Query vectors and Cypher parameters are transmitted synchronously.")
    add_p(doc,
        "• LLM Inference Channel: All agents (ReaderAgent, PlannerAgent, ComparisonAgent, GapAnalyzer, VerifierAgent) communicate with the local Qwen LLM "
        "inference daemon via persistent HTTP connection keep-alive pools targeting http://127.0.0.1:8100/v1/chat/completions. Responses are validated "
        "via Pydantic schemas and json_repair error handlers.")

    # 3.2.8 Data Flow Diagrams
    add_subsec_heading(doc, "3.2.8 Data Flow Diagrams (DFD Level 0 and Level 1)")
    add_p(doc,
        "Data Flow Diagrams visualize how information traverses the system, identifying external entities, processing functions, and persistent data stores. "
        "Figure 3.7 presents the Context-Level DFD (Level 0), while Figure 3.8 presents the Decomposed First-Level DFD (Level 1).")

    add_fig(doc, "fig3_7_dfd_level0.png", 
            "Figure 3.7: Data Flow Diagram Level 0 (Context Diagram) of ResearchMind Platform", width_inches=6.0)

    add_fig(doc, "fig3_8_dfd_level1.png", 
            "Figure 3.8: Data Flow Diagram Level 1 (Functional Decomposition of Core Processing Subsystems)", width_inches=6.0)

    add_p(doc,
        "In DFD Level 0 (Figure 3.7), the ResearchMind system boundary is established between four primary external entities: the Academic Researcher, "
        "External Academic Repositories (arXiv, OpenAlex), the Local LLM Server, and Persistent Data Stores. In DFD Level 1 (Figure 3.8), the system is "
        "functionally decomposed into five interconnected processes: Process 1.0 (Paper Ingestion & Layout Parsing), Process 2.0 (Dense Embedding & Graph Indexing), "
        "Process 3.0 (Hybrid Dense-Graph Retrieval), Process 4.0 (Multi-Agent Synthesis & Comparison), and Process 5.0 (Citation Auditing & Verification).")

    # 3.2.9 UML Deployment Diagram
    add_subsec_heading(doc, "3.2.9 UML Deployment Diagram and Hardware Topology")
    add_p(doc,
        "The UML Deployment Diagram in Figure 3.9 maps the software runtime artifacts to physical hardware nodes, network protocols, and execution tiers.")

    add_fig(doc, "fig3_9_deployment_diagram.png", 
            "Figure 3.9: UML Deployment Diagram Illustrating Multi-Tier Network and Hardware Mapping", width_inches=6.0)

    add_p(doc,
        "The deployment topology encompasses three execution tiers: (1) The Client Workstation Tier executing modern web browsers (Chrome, Firefox, Safari) "
        "running the responsive TailwindCSS academic workspace; (2) The Application Host Node running Python 3.11/3.13, FastAPI on Uvicorn ASGI server (port 8000), "
        "MinerU layout engine, and PyTorch CUDA runtime; and (3) The Service and Database Tier hosting the Qwen-Research LLM inference daemon (port 8100), "
        "Qdrant Vector Database (port 6333), and Neo4j Enterprise Graph Engine (Bolt port 7687). All inter-service traffic runs locally over high-speed "
        "loopback virtual networking (127.0.0.1), eliminating external network latency and securing sensitive research data.")

    # 3.2.10 Database Design
    add_subsec_heading(doc, "3.2.10 Database Design (E-R Diagram and Neo4j Graph Schema)")
    add_p(doc,
        "A central innovation of ResearchMind is its Dual-Layer Database Architecture, uniting an ACID-compliant Property Graph Schema (Neo4j) with "
        "a High-Dimensional Approximate Nearest Neighbor Vector Index (Qdrant). Figure 3.10 models the complete database entity-relationship schema.")

    add_fig(doc, "fig3_10_database_er_diagram.png", 
            "Figure 3.10: Database Entity-Relationship (E-R) and Neo4j Graph Topological Schema", width_inches=6.2)

    add_p(doc,
        "Tables 3.2, 3.3, and 3.4 detail the exact entity specifications, relationship constraints, and vector collection metadata schemas.")

    neo4j_nodes_data = [
        ("Paper", "id (String, PK)", "Unique document identifier (UUIDv4 or SHA256 hex digest)"),
        ("Paper", "title (String)", "Full scholarly title of the manuscript"),
        ("Paper", "doi (String)", "Normalized Digital Object Identifier (e.g., '10.1109/TMI.2024.1209')"),
        ("Paper", "openalex_id (String)", "Canonical OpenAlex Work ID (e.g., 'W2741809807')"),
        ("Paper", "arxiv_id (String)", "Normalized arXiv preprint accession code (e.g., '2401.09845')"),
        ("Paper", "publication_year (Integer)", "Calendar year of formal publication or preprint deposition"),
        ("Section", "id (String, PK)", "Composite identifier formatted as '{document_id}:section:{name}'"),
        ("Section", "name (String)", "Verbatim section heading extracted from document layout"),
        ("Section", "level (Integer)", "Hierarchical heading level (1 for major chapter/section, 2 for subsection)"),
        ("Chunk", "id (String, PK)", "Canonical chunk identifier formatted as '{document_id}_chunk_{number}'"),
        ("Chunk", "number (Integer)", "Zero-indexed sequential integer indicating position in document"),
        ("Chunk", "text (String)", "Full uncorrupted text passage content (up to 1,000 words)"),
        ("Chunk", "document_id (String, FK)", "Foreign key reference linking chunk to parent Paper node"),
    ]
    add_tbl(doc, "Table 3.2: Neo4j Knowledge Graph Node Types, Entity Properties, and Topological Roles",
            ["Node Label", "Property Field Name & Type", "Description and Data Integrity Constraints"],
            neo4j_nodes_data, col_widths=[1.5, 2.0, 3.5])

    neo4j_edges_data = [
        ("(:Paper)-[:HAS_SECTION]->(:Section)", "One-to-Many", "Connects paper node to all structural sections extracted from layout."),
        ("(:Paper)-[:HAS_CHUNK]->(:Chunk)", "One-to-Many", "Connects paper node to all constituent sequential text chunks."),
        ("(:Chunk)-[:BELONGS_TO]->(:Section)", "Many-to-One", "Links individual text chunk to its immediate parent section heading."),
        ("(:Chunk)-[:NEXT_CHUNK]->(:Chunk)", "One-to-One", "Ordered linear relationship linking chunk N to chunk N+1 within document."),
        ("(:Paper)-[:CITES]->(:Paper)", "Many-to-Many", "Direct bibliographic citation link between citing and cited paper nodes."),
    ]
    add_tbl(doc, "Table 3.3: Neo4j Knowledge Graph Relationship Types, Source/Target Mappings, and Constraints",
            ["Relationship Pattern", "Cardinality", "Structural Function in GraphRAG Expansion"],
            neo4j_edges_data, col_widths=[2.4, 1.2, 3.4])

    qdrant_schema_data = [
        ("collection_name", "String", "researchmind_papers"),
        ("vector_size", "Integer", "1024 dimensions (matching BGE-M3 dense projection)"),
        ("distance_metric", "Metric Enum", "Cosine Distance (Normalized Dot Product)"),
        ("point_id", "UUIDv5 (String)", "Deterministic UUID generated from SHA-256 digest of canonical chunk_id"),
        ("payload.document_id", "String (Indexed)", "Unique identifier of the parent academic manuscript"),
        ("payload.chunk_id", "String (Indexed)", "Canonical chunk identifier ({document_id}_chunk_{chunk_number})"),
        ("payload.title", "String", "Full title of the manuscript for inline citation rendering"),
        ("payload.section", "String (Indexed)", "Section heading in which the text chunk resides"),
        ("payload.text", "String", "Full textual passage indexed for dense semantic matching"),
        ("payload.doi", "String (Indexed)", "Digital Object Identifier for direct bibliographic linking"),
        ("payload.publication_year", "Integer", "Publication year for chronological relevance re-ranking"),
    ]
    add_tbl(doc, "Table 3.4: Qdrant Vector Database Collection Specifications and Payload Metadata Fields",
            ["Configuration / Field", "Data Type", "Operational Specification and Indexing Role"],
            qdrant_schema_data, col_widths=[2.0, 1.5, 3.5])

    # -------------------------------------------------------------
    # 3.3 User Interface Design
    # -------------------------------------------------------------
    add_sec_heading(doc, "3.3 User Interface Design")
    
    add_p(doc,
        "The user interface of ResearchMind is engineered to bridge advanced multi-agent intelligence with the practical, daily habits of scholarly "
        "writing and literature analysis. Designed in accordance with Nielsen's usability heuristics and modern Material/Tailwind design principles, "
        "the UI incorporates five specialized operational views:")

    add_p(doc,
        "1. Academic Conversational Canvas: The primary chat interface replaces conventional simplistic chatbot messaging with a structured research workspace. "
        "User questions appear in clear prompt cards, while agent responses are formatted in publication-grade Times New Roman typography. All factual assertions "
        "feature interactive, clickable inline bracketed citations [1], [2]. Clicking a citation pill smoothly expands an evidence inspection drawer revealing "
        "the verbatim source passage, section title, parent paper title, and DOI link.")

    add_p(doc,
        "2. Paper Explorer & Discovery Hub: Allows researchers to execute real-time academic searches across OpenAlex and arXiv. Search results display "
        "relevance scores (direct vs related), publication dates, author rosters, open-access status badges, and single-click 'Process Paper' buttons "
        "that trigger background PDF downloading, layout parsing, and dual-store indexing.")

    add_p(doc,
        "3. Cross-Paper Comparison Matrix View: Renders responsive, five-column comparative tables contrasting methodologies, benchmarks, evaluation "
        "metrics, and author limitations across selected paper cohorts, complete with copy-to-clipboard markdown and export utilities.")

    add_p(doc,
        "4. Research Gap & Hypothesis Blueprint Interface: Visualizes identified literature deficiencies categorized by severity (High, Medium, Low) "
        "alongside synthesized hypotheses and concrete experiment designs detailing proposed neural architectures, baseline models, and target benchmarks.")

    add_p(doc,
        "5. Citation Verifier & Claim Audit Dashboard: Provides an empirical fact-checking workstation where researchers paste a scientific statement "
        "and receive an authoritative veracity badge (SUPPORTED, CONTRADICTED, PARTIALLY SUPPORTED / OVERCLAIM, UNRESOLVED), accompanied by a "
        "quantitative confidence meter, decisive quoted excerpts, and citation fidelity critiques.")

    # -------------------------------------------------------------
    # 3.4 Methodology
    # -------------------------------------------------------------
    add_sec_heading(doc, "3.4 Methodology")
    
    add_p(doc,
        "The overarching scientific methodology governing the ResearchMind project is structured into six sequential, rigorous phases:")
    add_p(doc,
        "• Phase 1: Literature Corpus Acquisition: Assembling a diverse, representative corpus of peer-reviewed papers spanning computational vision, "
        "neuromorphic computing, biomedical imaging, and natural language processing from arXiv, IEEE, Springer, and Nature Open Access.")
    add_p(doc,
        "• Phase 2: Document Layout Normalization: Implementing MinerU deep layout analysis to strip header/footer boilerplate and parse hierarchical "
        "sections into normalized JSON schema.")
    add_p(doc,
        "• Phase 3: Dual-Layer Topological & Dense Indexing: Generating 1,024-dim BGE-M3 embeddings, indexing vectors in Qdrant with Cosine similarity, "
        "and instantiating the Neo4j property graph.")
    add_p(doc,
        "• Phase 4: Multi-Agent Protocol Engineering: Authoring and tuning prompt budgets, temperature parameters, and deterministic fallbacks for "
        "AssistantService, ReaderAgent, PlannerAgent, ComparisonAgent, GapAnalyzer, and VerifierAgent.")
    add_p(doc,
        "• Phase 5: Empirical Benchmarking and Verification: Conducting comparative evaluations against baseline models (ChatGPT-4o, Elicit, Semantic Scholar) "
        "measuring NDCG@5, MRR, Precision@5, hallucination rate, and verification F1 score.")
    add_p(doc,
        "• Phase 6: System Hardening and Documentation: Profiling end-to-end response latency, stress-testing concurrent API requests, and compiling "
        "this comprehensive Major Project report.")

print("Chapter 3 module loaded.")
