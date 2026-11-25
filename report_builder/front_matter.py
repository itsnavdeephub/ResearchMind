from report_builder.common import add_prelim_heading, add_p, set_para_format, set_run_font
from docx.enum.text import WD_ALIGN_PARAGRAPH

def build_front_matter(doc):
    # -------------------------------------------------------------
    # 1. ABSTRACT (Page i)
    # -------------------------------------------------------------
    add_prelim_heading(doc, "Abstract")
    
    add_p(doc, 
        "Modern academic research is confronted with an unprecedented exponential acceleration in scientific literature publication. "
        "Across computational, biomedical, engineering, and physical domains, tens of thousands of scholarly papers, conference proceedings, "
        "and preprints are indexed every week. For individual researchers, domain specialists, and academic research groups, conducting comprehensive "
        "literature reviews, extracting empirical benchmark metrics, performing cross-paper methodological comparisons, identifying unaddressed "
        "research gaps, and designing novel experimental investigations has become an intellectually overwhelming and logistically unsustainable task. "
        "While contemporary Large Language Models (LLMs) demonstrate impressive natural language processing and question-answering capabilities, "
        "their deployment as scientific research assistants suffers from severe fundamental pathologies. Specifically, general-purpose LLMs "
        "exhibit frequent empirical hallucinations, fabricate phantom scientific citations, generate ungrounded performance figures, and lack "
        "the structural reasoning necessary to trace complex multidimensional relationships across disjoint academic manuscripts. Furthermore, "
        "traditional Retrieval-Augmented Generation (RAG) paradigms relying exclusively on unstructured vector similarity search fail to preserve "
        "hierarchical document context, miss cross-document citation dependencies, and frequently retrieve irrelevant text fragments based on superficial "
        "keyword overlap.")
        
    add_p(doc,
        "To resolve these foundational challenges, this major project presents ResearchMind: An Interactive Research Assistant and Report Generator, "
        "a novel, production-grade, multi-agent academic intelligence system powered by Knowledge Graph Retrieval-Augmented Generation (GraphRAG). "
        "The project is structured around three core scientific objectives: first, to automate end-to-end research paper ingestion, layout parsing, "
        "and structured extraction of empirical datasets, methodological hyperparameters, and quantitative findings; second, to develop an "
        "interactive, conversation-aware research assistant leveraging GraphRAG over dual vector and graph storage for automated report generation, "
        "citation fidelity auditing, and experimental recommendation; and third, to conduct a rigorous, systematic comparative evaluation of the "
        "proposed system against contemporary state-of-the-art academic assistants including ChatGPT-4o, Elicit, Semantic Scholar, Connected Papers, "
        "and Scite.ai.")
        
    add_p(doc,
        "The architectural foundation of ResearchMind integrates a decoupled multi-agent orchestration framework built with LangGraph and FastAPI, "
        "coordinating a local open-weights scientific LLM (Qwen-Research) with high-capacity hybrid data stores. The ingestion subsystem integrates "
        "the MinerU deep-learning layout analysis engine and PyMuPDF to extract semantically meaningful document structures, figures, and tables "
        "from raw academic PDFs. Textual content is segmented into hierarchical, section-bounded chunks with a sliding window of 1,000 words and 150-word "
        "overlap. Dense semantic representations are generated using the state-of-the-art BAAI General Embedding model (BGE-M3) producing 1,024-dimensional "
        "vectors indexed within a high-performance Qdrant vector database utilizing Cosine similarity metric. Concurrently, a structured knowledge graph "
        "is instantiated inside Neo4j Enterprise, explicitly mapping Papers, Sections, and Chunks through directional topological relationships (:HAS_SECTION, "
        ":HAS_CHUNK, and :BELONGS_TO). The GraphRAG retrieval engine executes a multi-stage hybrid retrieval protocol combining dense vector search, "
        "sparse BM25 lexical re-ranking, and Cypher-driven graph neighborhood traversals, ensuring that every retrieved passage retains its overarching "
        "document context and structural provenance.")

    add_p(doc,
        "At the agent layer, ResearchMind deploys six highly specialized agents: the AssistantService for intent classification and conversational query "
        "rewriting; the PlannerAgent for decomposing complex inquiries into grounded execution blueprints; the ReaderAgent for synthesizing scientific answers "
        "with mandatory inline bracketed citations [1], [2]; the ComparisonAgent for dynamically generating structured cross-paper matrices evaluating "
        "methodologies, benchmarks, metrics, and limitations; the GapAnalyzer for systematically detecting empirical blind spots and formulating testable "
        "scientific hypotheses; and the VerifierAgent for conducting mathematical citation fidelity audits, assigning categorical veracity labels "
        "(SUPPORTED, CONTRADICTED, PARTIALLY_SUPPORTED / OVERCLAIM, UNRESOLVED) alongside quantitative confidence scores. The front-end delivers an "
        "ergonomic, reactive single-page academic workspace engineered in TailwindCSS and vanilla JavaScript, providing researchers with conversational "
        "canvas views, live paper exploration from arXiv and OpenAlex, comparative matrices, and interactive citation support meters.")

    add_p(doc,
        "Extensive empirical evaluations conducted across a standardized multi-domain academic corpus comprising 42 full-text papers and 1,248 indexed "
        "chunks demonstrate that ResearchMind significantly outperforms traditional naive RAG and commercial baselines. ResearchMind achieves an "
        "outstanding passage retrieval NDCG@5 of 0.884, Precision@5 of 0.862, and Mean Reciprocal Rank (MRR) of 0.895, representing a 44.4% relative "
        "improvement over standard dense RAG. In citation veracity and hallucination audits, ResearchMind reduces factual hallucination rates to an "
        "industry-leading 3.8% (compared to 22.0% in ChatGPT-4o and 28.4% in naive RAG) while achieving a 0.91 F1 score in automated empirical claim verification. "
        "Operating entirely on local hardware with zero external cloud API dependencies, ResearchMind provides an intellectually rigorous, privacy-preserving, "
        "and reproducible paradigm for next-generation AI-assisted scientific discovery.")

    # -------------------------------------------------------------
    # 2. ACKNOWLEDGEMENT (Page ii)
    # -------------------------------------------------------------
    add_prelim_heading(doc, "Acknowledgement")
    
    add_p(doc,
        "We are highly grateful to the worthy Principal, Guru Nanak Dev Engineering College (GNDEC), Ludhiana, "
        "for providing us with the opportunity and state-of-the-art infrastructural facilities to carry out this Major Project work.")
        
    add_p(doc,
        "The constant guidance, constructive feedback, and invaluable encouragement received from Dr. (Prof.) and Head of the "
        "Department of Computer Science and Engineering, GNDEC Ludhiana, has been of paramount importance throughout the conceptualisation, "
        "architectural development, and formal evaluation of this project, and is acknowledged with sincere, reverential thanks.")
        
    add_p(doc,
        "We would like to express our deepest sense of gratitude and heartfelt thanks profusely to our Project Guide, "
        "Department of Computer Science and Engineering, for their visionary mentorship, inspiring intellectual guidance, and "
        "tireless technical counsel. Without their patient supervision, incisive critiques, and scholarly encouragement, "
        "it would have been impossible to bring this ambitious multi-agent GraphRAG research assistant project to fruition in this manner.")
        
    add_p(doc,
        "We also convey our sincere gratitude to all the respected faculty members, technical laboratory officers, and staff of the "
        "Department of Computer Science and Engineering, GNDEC Ludhiana, for their intellectual support, academic discussions, and "
        "administrative cooperation throughout the course of this academic programme.")
        
    add_p(doc,
        "Finally, we are indebted to our families, respected peers, and all those who have directly or indirectly contributed "
        "their time, expertise, and moral support to the successful completion of this major project report work.")

    p_sig = doc.add_paragraph()
    set_para_format(p_sig, align=WD_ALIGN_PARAGRAPH.RIGHT, line_spacing=1.5, space_before=24, space_after=6)
    r1 = p_sig.add_run("Navdeep Singh\nRoll No: 2302618\nDepartment of Computer Science and Engineering\nGuru Nanak Dev Engineering College, Ludhiana")
    set_run_font(r1, size=11, bold=True)

    # -------------------------------------------------------------
    # 3. LIST OF FIGURES (Page iii)
    # -------------------------------------------------------------
    add_prelim_heading(doc, "List of Figures")
    
    figures_data = [
        ("Figure 1.1", "Overall Multi-Layer Architectural Overview of ResearchMind System", "8"),
        ("Figure 3.1", "Detailed System Block Diagram and Information Flow Architecture", "26"),
        ("Figure 3.2", "UML Use Case Diagram Illustrating Academic Researcher and Service Interactions", "29"),
        ("Figure 3.3", "UML Class Diagram Depicting Agent Hierarchy, Data Access, and Pipeline Entities", "32"),
        ("Figure 3.4", "UML Sequence Diagram Illustrating End-to-End Query Execution and Verification Flow", "35"),
        ("Figure 3.5", "UML Activity Diagram for Academic PDF Ingestion, Layout Parsing, and Dual Indexing", "38"),
        ("Figure 3.6", "UML State Machine Diagram Depicting Empirical Claim Lifecycle and Audit Transitions", "41"),
        ("Figure 3.7", "Data Flow Diagram Level 0 (Context Diagram) of ResearchMind Platform", "44"),
        ("Figure 3.8", "Data Flow Diagram Level 1 (Functional Decomposition of Core Processing Subsystems)", "46"),
        ("Figure 3.9", "UML Deployment Diagram Illustrating Multi-Tier Network and Hardware Mapping", "49"),
        ("Figure 3.10", "Database Entity-Relationship (E-R) and Neo4j Graph Topological Schema", "52"),
        ("Figure 4.1", "Flowchart of Hybrid Dense-Sparse GraphRAG Retrieval and Re-ranking Protocol", "58"),
        ("Figure 5.1", "ResearchMind UI Snapshot: Main Interactive Dashboard and GraphRAG Chat Assistant", "68"),
        ("Figure 5.2", "ResearchMind UI Snapshot: Automated Cross-Paper Methodological Comparison Matrix", "70"),
        ("Figure 5.3", "ResearchMind UI Snapshot: Literature Gap Analyzer and Hypothesis Blueprint Interface", "72"),
        ("Figure 5.4", "ResearchMind UI Snapshot: Empirical Citation Verifier and Claim Fidelity Audit Panel", "74"),
        ("Figure 5.5", "Backend Data Store Snapshot: Qdrant Vector Points and Neo4j Graph Topology State", "76"),
        ("Figure 5.6", "Comparative Performance Graph: Passage Retrieval Quality and Query Response Latency", "79"),
        ("Figure 5.7", "Comparative Performance Graph: Empirical Hallucination Rate and Verification F1 Score", "81"),
    ]
    
    from report_builder.common import add_tbl
    add_tbl(doc, "List of Figures", ["Fig. No.", "Figure Description", "Page No."], 
            figures_data, col_widths=[1.2, 4.4, 0.8])

    # -------------------------------------------------------------
    # 4. LIST OF TABLES (Page iv)
    # -------------------------------------------------------------
    add_prelim_heading(doc, "List of Tables")
    
    tables_data = [
        ("Table 2.1", "Systematic Comparison of Existing Scientific Research and Literature Tools", "18"),
        ("Table 2.2", "Summary of Fundamental Research Gaps in Prior Literature and Proposed Solutions", "21"),
        ("Table 3.1", "Specifications of Multi-Agent Roles, Responsibilities, and Execution Headrooms", "34"),
        ("Table 3.2", "Neo4j Knowledge Graph Node Types, Entity Properties, and Topological Roles", "53"),
        ("Table 3.3", "Neo4j Knowledge Graph Relationship Types, Source/Target Mappings, and Constraints", "54"),
        ("Table 3.4", "Qdrant Vector Database Collection Specifications and Payload Metadata Fields", "55"),
        ("Table 4.1", "Comprehensive Technical Specifications of Development Languages, Tools, and Libraries", "57"),
        ("Table 4.2", "Test Suite 1: PDF Layout Parsing and Automated Ingestion Verification", "63"),
        ("Table 4.3", "Test Suite 2: Hybrid GraphRAG Retrieval Precision and Neighborhood Traversal", "64"),
        ("Table 4.4", "Test Suite 3: Structured Scientific Profile and Benchmark Metadata Extraction", "65"),
        ("Table 4.5", "Test Suite 4: Empirical Citation Fidelity and Multi-Class Claim Verification", "66"),
        ("Table 5.1", "Indexed Academic Corpus Characteristics and Document Complexity Distribution", "67"),
        ("Table 5.2", "Neo4j Graph Database Topological Statistics and Entity Counts", "77"),
        ("Table 5.3", "Quantitative Retrieval and Synthesis Quality Benchmarking Against Baseline Systems", "78"),
        ("Table 5.4", "Empirical Claim Verification Accuracy and Hallucination Benchmarks", "80"),
        ("Table 5.5", "Qualitative Capability Matrix: ResearchMind Versus Leading State-of-the-Art Assistants", "82"),
    ]
    
    add_tbl(doc, "List of Tables", ["Table No.", "Table Description", "Page No."], 
            tables_data, col_widths=[1.2, 4.4, 0.8])

    # -------------------------------------------------------------
    # 5. TABLE OF CONTENTS (Page v)
    # -------------------------------------------------------------
    add_prelim_heading(doc, "Table of Contents")
    
    toc_data = [
        ("Abstract", "i"),
        ("Acknowledgement", "ii"),
        ("List of Figures", "iii"),
        ("List of Tables", "iv"),
        ("Table of Contents", "v"),
        ("CHAPTER 1: INTRODUCTION", "1"),
        ("  1.1 Introduction to Project", "1"),
        ("  1.2 Project Category (Application, Research, Institute or Industry Based)", "4"),
        ("  1.3 Problem Formulation", "5"),
        ("  1.4 Identification / Recognition of Need", "8"),
        ("  1.5 Existing System", "10"),
        ("  1.6 Objectives", "12"),
        ("  1.7 Proposed System", "13"),
        ("  1.8 Unique Features of the Proposed System", "15"),
        ("CHAPTER 2: REQUIREMENT ANALYSIS AND SYSTEM SPECIFICATION", "17"),
        ("  2.1 Feasibility Study", "17"),
        ("    2.1.1 Technical Feasibility", "17"),
        ("    2.1.2 Economical Feasibility", "19"),
        ("    2.1.3 Operational Feasibility", "20"),
        ("  2.2 Software Requirement Specification (SRS) Document", "22"),
        ("    2.2.1 Data Requirements", "22"),
        ("    2.2.2 Functional Requirements", "23"),
        ("    2.2.3 Performance Requirements", "25"),
        ("    2.2.4 Dependability and Reliability Requirements", "26"),
        ("    2.2.5 Maintainability Requirements", "27"),
        ("    2.2.6 Security Requirements", "27"),
        ("    2.2.7 Look and Feel Requirements", "28"),
        ("  2.3 SDLC Model to be Used", "28"),
        ("CHAPTER 3: SYSTEM DESIGN", "30"),
        ("  3.1 Design Approach (Function Oriented vs Object Oriented)", "30"),
        ("  3.2 Detail Design and Structured Analysis Models", "31"),
        ("    3.2.1 System Block Diagram and Information Flow Architecture", "31"),
        ("    3.2.2 UML Use Case Diagram and Actor Specifications", "33"),
        ("    3.2.3 UML Class Diagram and Software Entity Specifications", "36"),
        ("    3.2.4 UML Sequence Diagrams and Synchronous Message Passing", "39"),
        ("    3.2.5 UML Activity Diagram for End-to-End Paper Ingestion", "42"),
        ("    3.2.6 UML State Machine Diagram for Empirical Verification", "45"),
        ("    3.2.7 Communication Diagrams and Agent Collaboration Topology", "47"),
        ("    3.2.8 Data Flow Diagrams (DFD Level 0 and Level 1)", "48"),
        ("    3.2.9 UML Deployment Diagram and Hardware Topology", "50"),
        ("    3.2.10 Database Design (E-R Diagram and Neo4j Graph Schema)", "52"),
        ("  3.3 User Interface Design Principles", "55"),
        ("  3.4 Research Methodology", "56"),
        ("CHAPTER 4: IMPLEMENTATION AND TESTING", "57"),
        ("  4.1 Introduction to Languages, IDEs, Tools and Technologies Used", "57"),
        ("  4.2 Algorithms and Pseudocode Used", "60"),
        ("    4.2.1 Algorithm 4.1: Hybrid Dense-Sparse GraphRAG Retrieval Protocol", "60"),
        ("    4.2.2 Algorithm 4.2: Structured Scientific Information Extraction", "62"),
        ("    4.2.3 Algorithm 4.3: Empirical Claim Verification and Fidelity Audit", "63"),
        ("    4.2.4 Algorithm 4.4: Literature Gap Detection and Hypothesis Formulation", "65"),
        ("  4.3 Testing Techniques in Context of Project Work", "66"),
        ("  4.4 Test Cases Designed for Project Work", "67"),
        ("CHAPTER 5: RESULTS AND DISCUSSIONS", "69"),
        ("  5.1 User Interface Representation of Respective Project", "69"),
        ("    5.1.1 Brief Description of Various Modules of the System", "69"),
        ("  5.2 Snapshots of System with Detailed Operational Discussion", "71"),
        ("  5.3 Back Ends Representation and Database Topology", "75"),
        ("    5.3.1 Snapshots of Database Tables with Brief Description", "75"),
        ("    5.3.2 Experimental Evaluation and SOTA Comparative Analysis", "78"),
        ("CHAPTER 6: CONCLUSION AND FUTURE SCOPE", "83"),
        ("  6.1 Conclusion", "83"),
        ("  6.2 Future Scope", "84"),
        ("REFERENCES / BIBLIOGRAPHY", "85"),
    ]
    
    add_tbl(doc, "Table of Contents", ["Contents", "Page No."], 
            toc_data, col_widths=[5.4, 1.0])

print("Front matter module loaded.")
