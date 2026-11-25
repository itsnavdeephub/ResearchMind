from report_builder.common import add_chapter_title, add_sec_heading, add_subsec_heading, add_p, add_fig

def build_chapter1(doc):
    add_chapter_title(doc, "1", "Introduction")
    
    # -------------------------------------------------------------
    # 1.1 Introduction to Project
    # -------------------------------------------------------------
    add_sec_heading(doc, "1.1 Introduction to Project")
    
    add_p(doc,
        "The global scientific enterprise is currently experiencing an epochal transformation marked by an exponential surge in scholarly "
        "production. Across virtually every scientific and technical discipline—from computer science, machine learning, and quantum information "
        "to biotechnology, computational medicine, and renewable energy—the volume of published research articles, conference proceedings, "
        "and preprints is compounding at a rate that outstrips the processing capacity of human cognition. In fields such as artificial intelligence "
        "and computational ophthalmology, hundreds of manuscripts are deposited onto public preprint repositories such as arXiv, bioRxiv, and medRxiv "
        "each day. Consequently, academic researchers, industrial scientists, doctoral candidates, and research laboratories face an unprecedented "
        "epistemological challenge: the sheer velocity and volume of literature make it extraordinarily difficult to maintain a comprehensive, "
        "up-to-date understanding of contemporary state-of-the-art developments, track the rapid evolution of empirical benchmarks, and identify "
        "genuine unaddressed scientific gaps.")
        
    add_p(doc,
        "Traditional mechanisms for scientific literature discovery—predominantly keyword-driven search engines, bibliographic indexing databases, "
        "and citation indexers—were architected during an era of information scarcity. While tools such as Google Scholar, PubMed, IEEE Xplore, and "
        "Scopus excel at locating papers matching explicit lexical queries, they operate as passive document retrieval mechanisms. They cannot "
        "synthesize methodological paradigms across disjoint studies, disambiguate local dataset names into canonical scientific benchmarks, "
        "critique statistical evaluation metrics, or determine whether an empirical claim is truly corroborated by peer-reviewed evidence. "
        "The cognitive burden of reading hundreds of pages of technical prose, comparing experimental protocols across conflicting publications, "
        "and validating mathematical formulations continues to fall entirely upon the individual researcher.")

    add_p(doc,
        "In response to this intellectual bottleneck, recent advances in generative artificial intelligence and Large Language Models (LLMs) "
        "have prompted intense interest in autonomous academic assistants. Modern foundation models demonstrate remarkable fluency in natural "
        "language synthesis, technical summarization, and conceptual explanation. However, deploying off-the-shelf generative LLMs in high-stakes "
        "academic and scientific environments reveals critical architectural deficiencies. Chief among these is the pervasive problem of "
        "hallucination: LLMs routinely generate plausible-sounding but entirely fabricated citations, invent non-existent mathematical theorems, "
        "misattribute empirical findings, and distort benchmark accuracy numbers. Furthermore, commercial LLMs operate as stateless 'black boxes' "
        "with static knowledge cutoffs, incapable of dynamically querying local, private institutional research papers or tracing citations back "
        "to exact paragraph-level textual provenance.")

    add_p(doc,
        "To fundamentally resolve these limitations, this project introduces ResearchMind: An Interactive Research Assistant and Report Generator. "
        "ResearchMind represents a pioneering paradigm shift in scientific intelligence, replacing monolithic generative models with an integrated "
        "multi-agent framework grounded in Knowledge Graph Retrieval-Augmented Generation (GraphRAG). Rather than treating academic documents as "
        "isolated flat strings of text, ResearchMind constructs a deeply interconnected dual-layer knowledge architecture combining high-dimensional "
        "dense vector representations with topological graph structures. By explicitly modeling papers, sections, text chunks, datasets, methodologies, "
        "and citation networks in a structured graph database (Neo4j) alongside an enterprise vector engine (Qdrant), ResearchMind empowers a "
        "collaborative consortium of specialized AI agents to autonomously ingest raw PDFs, perform structured information extraction, synthesize "
        "cross-paper comparative matrices, detect literature gaps, formulate falsifiable scientific hypotheses, and audit citation fidelity "
        "with mathematical rigor.")

    # -------------------------------------------------------------
    # 1.2 Project Category
    # -------------------------------------------------------------
    add_sec_heading(doc, "1.2 Project Category (Application, Research, Institute or Industry Based)")
    
    add_p(doc,
        "ResearchMind belongs squarely to the dual category of an Advanced Research-Based Investigation and a Production-Grade Applied "
        "Software Engineering System (Research and Application Based). The project bridges fundamental theoretical inquiries in natural language "
        "processing (NLP), information retrieval, and knowledge representation with the empirical realization of an enterprise-grade academic assistant.")

    add_p(doc,
        "From a research perspective, the project makes three substantial academic contributions: "
        "First, it investigates the theoretical and empirical mechanics of Knowledge Graph Retrieval-Augmented Generation (GraphRAG) applied to complex "
        "scientific literature, establishing how structural section hierarchies and citation topologies mitigate the contextual fragmentation "
        "inherent in traditional vector-only RAG. Second, it designs and formalizes a decentralized multi-agent collaboration protocol using LangGraph, "
        "where specialized cognitive agents (Reader, Planner, Comparison, Gap Analyzer, and Verifier) operate with distinct prompt budgets, "
        "deterministic fallbacks, and verification loops. Third, it introduces an automated algorithmic framework for empirical citation fidelity "
        "auditing, formulating a multi-class verification taxonomy (SUPPORTED, CONTRADICTED, PARTIALLY_SUPPORTED / OVERCLAIM, UNRESOLVED) that "
        "quantitatively detects scientific exaggeration and miscitation in technical discourse.")

    add_p(doc,
        "From an application and industry perspective, ResearchMind is engineered as a robust, fully self-hosted software platform. Unlike "
        "proprietary cloud solutions that compromise research privacy and incur recurring API expenditures, ResearchMind is architected to operate "
        "entirely within institutional on-premise infrastructure. It incorporates a FastAPI backend, a high-throughput MinerU document layout parser, "
        "a 1,024-dimensional BGE-M3 embedding pipeline, a local Qwen-Research LLM server operating under an 8,192-token context headroom, and an "
        "interactive, accessible web interface developed in TailwindCSS. It directly serves the needs of university engineering departments, "
        "institutional research laboratories, doctoral research scholars, and scientific R&D organizations requiring reliable, reproducible, "
        "and verifiable academic intelligence.")

    # -------------------------------------------------------------
    # 1.3 Problem Formulation
    # -------------------------------------------------------------
    add_sec_heading(doc, "1.3 Problem Formulation")
    
    add_p(doc,
        "The central problem addressed by ResearchMind can be formally conceptualized across four interdependent dimensions: information overload, "
        "structural fragmentation, semantic hallucination, and methodological opacity in scientific literature analysis.")

    add_p(doc,
        "1. Mathematical Formulation of Literature Information Overload: Let D = {d_1, d_2, ..., d_N} denote a dynamic, unbounded corpus of "
        "academic research documents across a specific scientific domain. Each document d_i consists of heterogeneous unstructured components "
        "including abstract text A_i, structured body sections S_i = {s_i1, s_i2, ..., s_im}, mathematical equations E_i, empirical benchmark tables T_i, "
        "and a reference bibliography R_i. Given a complex user research inquiry Q requiring cross-document synthesis (e.g., 'Compare the architectural "
        "trade-offs and dataset evaluation metrics between spiking neural networks and graph convolutional models in diabetic retinopathy grading'), "
        "the objective is to identify an optimal subset of evidence passages E* subset D such that the mutual information between E* and Q is maximized "
        "while contextual redundancy is minimized. In traditional systems, searching across |D| > 10,000 documents via keyword matching yields either "
        "an overwhelming volume of low-precision matches or misses critical methodological nuances obscured by differing author terminologies.")

    add_p(doc,
        "2. The Context Fragmentation Pathology of Naive Vector RAG: Contemporary Retrieval-Augmented Generation systems attempt to solve this "
        "by segmenting documents into arbitrary fixed-size text chunks C = {c_1, c_2, ..., c_k} and projecting them into a dense vector space via an "
        "embedding encoder f: C -> R^d. Retrieval is governed by cosine distance between the embedded query f(Q) and chunk vectors f(c_j). "
        "However, scientific papers are highly structured hierarchical narratives. Arbitrary chunking severs the connection between an empirical "
        "result reported in a results section and the experimental caveats defined three pages earlier in the methodology section. When isolated chunks "
        "are passed to an LLM, the model lacks document-level situational awareness, leading to catastrophic misinterpretation of scientific data.")

    add_p(doc,
        "3. Epistemic Hallucination and Citation Fabrication: Autoregressive language models predict tokens based on statistical likelihood "
        "P(w_t | w_1, ..., w_{t-1}). In the absence of strict, deterministic retrieval constraints, an LLM presented with an academic prompt "
        "readily generates synthetic author names, fabricated Digital Object Identifiers (DOIs), and fictitious benchmark scores. In academic research, "
        "where policy, healthcare, and engineering decisions depend on empirical truth, such hallucinations represent severe intellectual liabilities.")

    add_p(doc,
        "4. Absence of Automated Gap Discovery and Experimental Guidance: While existing search tools can identify what has been published, "
        "they possess zero intrinsic capability to identify what has NOT been investigated. Detecting unaddressed scientific bottlenecks requires "
        "analyzing conflicting empirical claims across multiple studies, cross-referencing author-stated limitations, identifying under-represented "
        "evaluation benchmarks, and synthesizing this analysis into actionable, testable scientific hypotheses. No commercial or academic platform "
        "currently automates this workflow in an integrated, verifiable pipeline.")

    # -------------------------------------------------------------
    # 1.4 Identification / Recognition of Need
    # -------------------------------------------------------------
    add_sec_heading(doc, "1.4 Identification/Recognition of Need")
    
    add_p(doc,
        "The critical need for ResearchMind arises from the practical daily workflows of researchers, graduate scholars, academic supervisors, "
        "and peer reviewers. A rigorous analysis of contemporary academic workflows identifies five distinct institutional requirements:")

    add_p(doc,
        "• Need for Automated Structured Extraction: Ingesting dozens of PDF papers manually to compile literature review matrices consumes hundreds "
        "of hours of human labor. Researchers require an automated tool that extracts specific benchmark names (e.g., EyePACS, Messidor, GSM8K, "
        "APTOS 2019), quantitative metrics (AUC, F1, accuracy, latency), hyperparameter settings, explicit author limitations, and observed failure "
        "modes, directly linking every extracted entity to its exact verbatim quote in the source text.")

    add_p(doc,
        "• Need for High-Fidelity Graph-Aware Literature Retrieval: Traditional search engines return links to PDFs, leaving the researcher to skim "
        "through dense text. Naive vector search engines retrieve disjoint sentences. There is an urgent need for an intelligent system that preserves "
        "document topology, understanding that Chunk 14 belongs to Section '3.2 Model Architecture' of Paper X, and that Paper X directly cites Paper Y. "
        "GraphRAG addresses this precise need by unifying semantic embeddings with explicit knowledge graph traversals.")

    add_p(doc,
        "• Need for Autonomous Cross-Paper Methodological Benchmarking: When preparing grant proposals, literature surveys, or major project dissertations, "
        "scholars must construct comparative tables contrasting different architectural approaches. Compiling these matrices manually is error-prone. "
        "An automated agent that parses multi-paper cohorts and outputs publication-grade comparative matrices with mandatory inline citations is a vital need.")

    add_p(doc,
        "• Need for Automated Citation Veracity Auditing: With the rise of predatory publishing, retracted literature, and LLM-generated hallucinated "
        "citations, peer reviewers and researchers require an automated fact-checking engine capable of auditing any empirical proposition against "
        "indexed peer-reviewed literature, assigning rigorous verification verdicts and flagging empirical overclaims.")

    add_p(doc,
        "• Need for Institutional Data Privacy and Local Compute Sovereignty: Academic institutions and commercial laboratories frequently work "
        "with unpublished manuscripts, proprietary datasets, and confidential intellectual property. Commercial cloud-hosted AI tools present severe "
        "data leakage risks. There is an imperative need for a fully self-contained academic assistant that runs locally on commodity institutional "
        "workstations without transmitting confidential manuscripts to third-party proprietary servers.")

    # -------------------------------------------------------------
    # 1.5 Existing System
    # -------------------------------------------------------------
    add_sec_heading(doc, "1.5 Existing System")
    
    add_p(doc,
        "The contemporary landscape of scientific literature processing comprises three primary paradigms, each characterized by significant "
        "structural and operational constraints:")

    add_p(doc,
        "1. Traditional Bibliographic Search Engines (Google Scholar, PubMed, IEEE Xplore, Scopus): These platforms rely on inverted-index keyword "
        "search, Boolean operators, and citation count algorithms (e.g., PageRank variants). While comprehensive in their indexing coverage, they are "
        "semantically blind. They cannot interpret natural language research queries, cannot extract structured datasets or metrics from within "
        "the full-text PDF body, and provide no generative summarization or conversational interaction.")

    add_p(doc,
        "2. First-Generation AI Literature Assistants (Elicit, Consensus, SciSpace, Semantic Scholar Semantic Reader): These tools integrate "
        "standard vector embeddings with generative LLMs to extract abstracts and answer simple research questions. However, they suffer from "
        "four major drawbacks: (a) they operate almost exclusively on paper abstracts rather than full-text sections, missing in-depth methodological "
        "details and failure cases; (b) they use naive chunk-based RAG without graph context, frequently retrieving out-of-context sentences; (c) they "
        "lack automated gap analysis and hypothesis formulation modules; and (d) they are closed-source, cloud-dependent commercial products requiring "
        "costly monthly subscriptions and exposing user search histories to commercial tracking.")

    add_p(doc,
        "3. Standalone General-Purpose Large Language Models (ChatGPT-4o, Claude 3.5 Sonnet, Gemini Pro): While exceptionally capable in reasoning, "
        "standalone LLMs lack direct access to local institutional libraries, have fixed temporal knowledge cutoffs, hallucinate citations in up "
        "to 22% of scientific responses, and cannot perform deterministic verification against ground-truth literature passages.")

    # -------------------------------------------------------------
    # 1.6 Objectives
    # -------------------------------------------------------------
    add_sec_heading(doc, "1.6 Objectives")
    
    add_p(doc,
        "To decisively overcome the limitations of existing systems, the ResearchMind project is defined and governed by three primary, "
        "formally evaluated scientific and engineering objectives:")

    add_p(doc,
        "1. Objective 1: To automate research paper processing and extraction of datasets, methods and key findings.\n"
        "   - To engineer an automated ingestion pipeline capable of parsing academic PDFs via deep layout analysis (MinerU and PyMuPDF).\n"
        "   - To implement a structured scientific information extractor (ResearchExtractor) utilizing a local LLM to extract empirical datasets "
        "(with canonical benchmark disambiguation, e.g., resolving local folder names to standardized benchmarks such as EyePACS, APTOS 2019, GSM8K, MATH),\n"
        "     computational architectures, experimental parameters, quantitative results, author limitations, and observed failure modes.\n"
        "   - To enforce strict quote-level textual validation, ensuring that every extracted entity is verifiable against verbatim section text.")

    add_p(doc,
        "2. Objective 2: To develop an interactive research assistant using GraphRAG for automated report generation and experimental recommendation.\n"
        "   - To construct a dual-storage architecture integrating the Qdrant vector database (indexing 1,024-dimensional BGE-M3 dense embeddings) "
        "with the Neo4j graph database (modeling Papers, Sections, and Chunks with topological structural relationships).\n"
        "   - To implement a multi-agent orchestration framework (LangGraph and FastAPI) coordinating specialized cognitive agents (Reader, Planner, "
        "Comparison, Gap Analyzer, and Verifier).\n"
        "   - To deliver automated cross-paper comparison matrices with mandatory inline citations [1], [2], literature gap detection, testable scientific "
        "hypothesis generation, and empirical claim verification with quantitative support meters.\n"
        "   - To engineer an ergonomic, responsive single-page web workspace supporting conversation-aware query rewriting and multi-turn academic dialogue.")

    add_p(doc,
        "3. Objective 3: To compare the proposed model with state of the art models.\n"
        "   - To establish a comprehensive experimental evaluation protocol benchmarking ResearchMind against leading state-of-the-art systems, "
        "including ChatGPT-4o, Elicit, Semantic Scholar, Connected Papers, and Scite.ai.\n"
        "   - To evaluate passage retrieval quality using standard information retrieval metrics: Normalized Discounted Cumulative Gain (NDCG@5), "
        "Precision@5, and Mean Reciprocal Rank (MRR).\n"
        "   - To evaluate factual hallucination rates, citation fidelity, claim verification accuracy (F1 score), and end-to-end query response latency, "
        "demonstrating the empirical superiority of the proposed multi-agent GraphRAG architecture.")

    # -------------------------------------------------------------
    # 1.7 Proposed System
    # -------------------------------------------------------------
    add_sec_heading(doc, "1.7 Proposed System")
    
    add_p(doc,
        "The proposed system, ResearchMind, is architectured as an end-to-end, multi-agent academic intelligence and report generation platform. "
        "Figure 1.1 depicts the high-level four-tier architectural organization of the proposed system, illustrating the continuous information flow "
        "from heterogeneous external paper repositories through ingestion, dual-layer indexing, multi-agent reasoning, and interactive web visualization.")

    add_fig(doc, "fig1_1_architectural_overview.png", 
            "Figure 1.1: Overall Multi-Layer Architectural Overview of ResearchMind System", width_inches=6.2)

    add_p(doc,
        "As illustrated in Figure 1.1, the ResearchMind platform is structured into four cooperative architectural layers:")
        
    add_p(doc,
        "1. Presentation Layer (Academic Web Workspace): Engineered using modern TailwindCSS, HTML5, and reactive JavaScript, this layer provides "
        "an intuitive graphical interface for academic workflows. It features a conversational research canvas, an automated paper discovery engine "
        "querying arXiv and OpenAlex, an interactive cross-paper comparison matrix generator, an automated gap analyzer, and an empirical citation "
        "audit dashboard. All research outputs adhere to publication-grade typography, rendering inline citations with clickable bibliographic links.")

    add_p(doc,
        "2. Multi-Agent Orchestration Layer: Built upon FastAPI and LangGraph, this layer implements a decentralized cognitive agent consortium. "
        "The AssistantService conducts real-time intent classification (routing inputs between ordinary chat and grounded research workflows) and "
        "executes conversational query rewriting to resolve contextual pronouns. The PlannerAgent decomposes inquiries into grounded multi-step plans. "
        "The ReaderAgent synthesizes retrieved evidence into structured prose with mandatory bracketed citations. The ComparisonAgent dynamically "
        "selects relevant papers and compiles standardized five-column matrices. The GapAnalyzer uncovers methodological blind spots and drafts "
        "experiment blueprints. The VerifierAgent audits empirical claims against ground-truth literature passages, assigning veracity verdicts and confidence scores.")

    add_p(doc,
        "3. Hybrid Retrieval (GraphRAG) Layer: This layer unites dense semantic retrieval with structural graph traversals. Incoming queries are "
        "encoded into 1,024-dimensional vectors via BGE-M3. Dense nearest-neighbor candidates are retrieved from Qdrant, while Neo4j executes Cypher "
        "queries to fetch section context, parent paper metadata, and sibling passage neighborhoods. A sparse BM25 algorithm re-ranks candidates, "
        "and a hybrid scoring function (70% dense + 30% lexical) selects the optimal top-5 evidence passages for agent synthesis.")

    add_p(doc,
        "4. Storage & Service Layer: Physical persistence is managed across two specialized database engines: Qdrant Vector Database (managing "
        "collection 'researchmind_papers' with HNSW indexing and Cosine distance) and Neo4j Graph Database (modeling topological nodes and relationships). "
        "Generative inference is executed locally by an optimized Qwen-Research LLM server running on an OpenAI-compatible HTTP interface at port 8100, "
        "guaranteeing complete data privacy, zero recurring operational costs, and deterministic execution.")

    # -------------------------------------------------------------
    # 1.8 Unique Features of the Proposed System
    # -------------------------------------------------------------
    add_sec_heading(doc, "1.8 Unique Features of the Proposed System")
    
    add_p(doc,
        "ResearchMind introduces several distinctive technical innovations that distinguish it from all existing academic assistants:")

    add_p(doc,
        "• True Dual-Store Knowledge GraphRAG: Unlike naive vector databases that discard structural hierarchy, ResearchMind simultaneously indexes "
        "dense semantic embeddings in Qdrant and topological document hierarchies in Neo4j. Every retrieved chunk is immediately enriched with its "
        "parent section heading, document title, and neighboring narrative context, eliminating out-of-context retrieval errors.")

    add_p(doc,
        "• Canonical Benchmark Disambiguation: The ResearchExtractor module incorporates a specialized canonical benchmark resolver that recognizes "
        "vague or colloquial author descriptions (e.g., 'retinal pictures', 'set1', 'our local dataset') and automatically maps them to standardized, "
        "globally recognized scientific benchmarks (e.g., EyePACS / Kaggle Diabetic Retinopathy Benchmark, APTOS 2019, Messidor, GSM8K, HumanEval), "
        "attaching direct web URLs and institutional repository links.")

    add_p(doc,
        "• Mandatory Inline Citation Grounding: The ReaderAgent and ComparisonAgent enforce strict prompt budgeting and architectural constraints "
        "requiring that every substantive factual claim, quantitative performance metric, or methodological description be immediately followed "
        "by an inline numerical citation [1], [2] linked to verified source evidence.")

    add_p(doc,
        "• Automated Scientific Hypothesis & Experiment Blueprinting: Beyond passive summarization, the GapAnalyzer agent examines literature "
        "inconsistencies and author-acknowledged limitations to dynamically formulate testable, falsifiable scientific hypotheses and complete "
        "experimental design proposals specifying target benchmarks, baseline architectures, and quantitative evaluation metrics.")

    add_p(doc,
        "• Rigorous Multi-Class Claim Verification: The VerifierAgent executes automated empirical audits on any scientific statement, classifying "
        "it as SUPPORTED, CONTRADICTED, PARTIALLY_SUPPORTED / OVERCLAIM, or UNRESOLVED. It extracts decisive primary quotations and calculates "
        "a mathematical confidence score, directly countering the proliferation of academic misinformation.")

    add_p(doc,
        "• Complete Institutional Privacy and Zero-Cost Local Execution: By running entirely on open-weights foundation models and self-hosted "
        "vector/graph databases, ResearchMind requires no external cloud subscriptions (such as OpenAI or Anthropic API keys), ensuring total "
        "confidentiality for proprietary or unpublished research manuscripts.")

print("Chapter 1 module loaded.")
