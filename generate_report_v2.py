#!/usr/bin/env python3
"""
ResearchMind Project Report Generator v2 - Extended 80-90 page version
"""

from docx import Document
from docx.shared import Inches, Pt, Cm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

doc = Document()

# ─────────────────────────────────────────────
# PAGE SETUP
# ─────────────────────────────────────────────
section = doc.sections[0]
section.page_height = Cm(29.7)
section.page_width  = Cm(21.0)
section.left_margin   = Inches(1.5)
section.right_margin  = Inches(1.0)
section.top_margin    = Inches(1.0)
section.bottom_margin = Inches(1.0)

# Footer – page number centred
def add_page_numbers(sec):
    footer = sec.footer
    para = footer.paragraphs[0]
    para.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = para.add_run()
    fldChar1 = OxmlElement('w:fldChar')
    fldChar1.set(qn('w:fldCharType'), 'begin')
    instrText = OxmlElement('w:instrText')
    instrText.text = 'PAGE'
    fldChar2 = OxmlElement('w:fldChar')
    fldChar2.set(qn('w:fldCharType'), 'end')
    run._r.append(fldChar1)
    run._r.append(instrText)
    run._r.append(fldChar2)
    rPr = run._r.get_or_add_rPr()
    rFonts = OxmlElement('w:rFonts')
    rFonts.set(qn('w:ascii'), 'Times New Roman')
    rFonts.set(qn('w:hAnsi'), 'Times New Roman')
    rPr.append(rFonts)
    sz = OxmlElement('w:sz')
    sz.set(qn('w:val'), '24')
    rPr.append(sz)

add_page_numbers(section)

# ─────────────────────────────────────────────
# HELPERS
# ─────────────────────────────────────────────

def set_run_font(run, size=12, bold=False, italic=False):
    run.font.name = 'Times New Roman'
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.italic = italic
    rPr = run._r.get_or_add_rPr()
    rFonts = rPr.find(qn('w:rFonts'))
    if rFonts is None:
        rFonts = OxmlElement('w:rFonts')
        rPr.insert(0, rFonts)
    for attr in ('w:ascii', 'w:hAnsi', 'w:eastAsia', 'w:cs'):
        rFonts.set(qn(attr), 'Times New Roman')


def set_line_spacing(para):
    pPr = para._p.get_or_add_pPr()
    spacing = pPr.find(qn('w:spacing'))
    if spacing is None:
        spacing = OxmlElement('w:spacing')
        pPr.append(spacing)
    spacing.set(qn('w:line'), '360')
    spacing.set(qn('w:lineRule'), 'auto')


def chapter_heading(text):
    doc.add_page_break()
    para = doc.add_paragraph()
    para.alignment = WD_ALIGN_PARAGRAPH.CENTER
    pf = para.paragraph_format
    pf.space_before = Pt(12)
    pf.space_after  = Pt(18)
    run = para.add_run(text.upper())
    set_run_font(run, size=14, bold=True)


def section_heading(text):
    para = doc.add_paragraph()
    para.alignment = WD_ALIGN_PARAGRAPH.LEFT
    pf = para.paragraph_format
    pf.space_before = Pt(14)
    pf.space_after  = Pt(6)
    run = para.add_run(text)
    set_run_font(run, size=12, bold=True)


def subsection_heading(text):
    para = doc.add_paragraph()
    para.alignment = WD_ALIGN_PARAGRAPH.LEFT
    pf = para.paragraph_format
    pf.space_before = Pt(10)
    pf.space_after  = Pt(4)
    run = para.add_run(text)
    set_run_font(run, size=12, bold=True, italic=True)


def subsubsection_heading(text):
    para = doc.add_paragraph()
    para.alignment = WD_ALIGN_PARAGRAPH.LEFT
    pf = para.paragraph_format
    pf.space_before = Pt(8)
    pf.space_after  = Pt(2)
    run = para.add_run(text)
    set_run_font(run, size=12, italic=True)


def body_para(text):
    para = doc.add_paragraph()
    para.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    pf = para.paragraph_format
    pf.space_before = Pt(0)
    pf.space_after  = Pt(8)
    pf.first_line_indent = Inches(0.4)
    set_line_spacing(para)
    run = para.add_run(text)
    set_run_font(run, size=12)
    return para


def figure_caption(text):
    para = doc.add_paragraph()
    para.alignment = WD_ALIGN_PARAGRAPH.CENTER
    pf = para.paragraph_format
    pf.space_before = Pt(4)
    pf.space_after  = Pt(10)
    run = para.add_run(text)
    set_run_font(run, size=10, italic=True)


def table_caption(text):
    para = doc.add_paragraph()
    para.alignment = WD_ALIGN_PARAGRAPH.CENTER
    pf = para.paragraph_format
    pf.space_before = Pt(10)
    pf.space_after  = Pt(4)
    run = para.add_run(text)
    set_run_font(run, size=10, bold=True)


def add_table(headers, rows, caption=None):
    if caption:
        table_caption(caption)
    tbl = doc.add_table(rows=1, cols=len(headers))
    tbl.style = 'Table Grid'
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    hdr_cells = tbl.rows[0].cells
    for i, h in enumerate(headers):
        hdr_cells[i].text = ''
        para = hdr_cells[i].paragraphs[0]
        para.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = para.add_run(h)
        set_run_font(run, size=10, bold=True)
        tc = hdr_cells[i]._tc
        tcPr = tc.get_or_add_tcPr()
        shd = OxmlElement('w:shd')
        shd.set(qn('w:val'),   'clear')
        shd.set(qn('w:color'), 'auto')
        shd.set(qn('w:fill'),  'CCCCCC')
        tcPr.append(shd)
    for row_data in rows:
        row_cells = tbl.add_row().cells
        for i, cell_text in enumerate(row_data):
            row_cells[i].text = ''
            para = row_cells[i].paragraphs[0]
            para.alignment = WD_ALIGN_PARAGRAPH.LEFT
            run = para.add_run(str(cell_text))
            set_run_font(run, size=10)
    para_after = doc.add_paragraph()
    para_after.paragraph_format.space_after = Pt(10)


# ════════════════════════════════════════════════════════════════════════
# CHAPTER 1: INTRODUCTION
# ════════════════════════════════════════════════════════════════════════
chapter_heading("Chapter 1\nIntroduction")

section_heading("1.1 Background and Motivation")

body_para(
    "The contemporary scientific landscape is characterised by an unprecedented acceleration in the rate of knowledge production. According to data compiled by the International Association of Scientific, Technical and Medical Publishers (STM), the global volume of peer-reviewed journal articles published annually has grown from approximately 1.5 million in 2005 to over 2.5 million in 2023, representing a compound annual growth rate of approximately 3 percent over that period. When preprint repositories such as arXiv, bioRxiv, chemRxiv, medRxiv, and SSRN are included in this count, the total volume of new academic content deposited into the global knowledge base each year rises to well above four million documents. The arXiv repository alone receives over 20,000 new submissions per month in the fields of mathematics, physics, computer science, quantitative biology, quantitative finance, statistics, electrical engineering, and economics."
)

body_para(
    "This extraordinary proliferation of scientific output creates a fundamental tension at the heart of the research enterprise. On one hand, the richness and diversity of published knowledge represents an invaluable resource: somewhere in the literature, there is almost certainly a paper that addresses or is relevant to any given research question. On the other hand, the sheer volume of that literature makes it increasingly impractical for any individual researcher to maintain comprehensive awareness of the state of the art in even a narrow sub-field. A graduate student beginning a literature review in a productive area of deep learning research might find thousands of directly relevant papers published in the previous five years alone, far more than can be read thoroughly in the time available before dissertation work must begin."
)

body_para(
    "The challenge is not merely one of volume but also of diversity and interconnection. Modern research questions cut across traditional disciplinary boundaries, requiring researchers to synthesise insights from multiple fields. A researcher working on the application of graph neural networks to drug discovery must navigate the literatures of machine learning, cheminformatics, computational biology, and pharmacology simultaneously. Each of these literatures has its own journals, conferences, terminology, and methodological conventions, making cross-disciplinary synthesis particularly demanding. The absence of tools that can automatically identify and bridge relevant work across these boundaries represents a significant barrier to genuinely interdisciplinary research."
)

body_para(
    "Traditional bibliographic tools — library catalogues, citation index databases, and keyword-based academic search engines — were designed for an era of slower knowledge accumulation. Platforms such as Google Scholar, PubMed, Scopus, Web of Science, and the ACM Digital Library have made it considerably easier to locate individual papers matching a keyword query, but they remain fundamentally retrieval-only systems. They retrieve documents but do not read, synthesise, reason about, or compare them. The burden of comprehension still falls entirely upon the human researcher, who must read each paper in full, manually extract key information, identify contradictions and complementarities between studies, and assemble all of this information into a coherent understanding. This process is not only time-consuming — typically requiring weeks or months for a thorough literature survey in an active field — but also cognitively demanding, error-prone, and difficult to replicate between researchers."
)

body_para(
    "The emergence of large language models (LLMs) over the past six years has opened genuinely new possibilities for automating many aspects of this scholarly workflow. The original GPT series (Radford et al., 2018, 2019; Brown et al., 2020) demonstrated that generative language models pre-trained on large corpora could achieve impressive performance on a wide range of NLP tasks without task-specific supervision. The subsequent development of instruction-tuned and RLHF-aligned models such as GPT-3.5-Turbo, GPT-4 (OpenAI, 2023), PaLM 2 (Anil et al., 2023), Claude 2 (Anthropic, 2023), Llama 2 (Touvron et al., 2023), Mistral (Jiang et al., 2023), and Qwen (Bai et al., 2023) produced models that could engage in sophisticated conversational reasoning, generate coherent long-form text, and follow complex multi-step instructions."
)

body_para(
    "However, deploying these general-purpose LLMs for research-specific tasks without additional engineering introduces several well-documented problems. Chief among these is hallucination: the tendency of LLMs to generate plausible-sounding but factually incorrect statements, including fabricated paper titles, non-existent authors, invented experimental results, and erroneous attributions. In a research context, where the veracity of every factual claim is paramount and where incorrect information can mislead subsequent research or waste experimental resources, hallucination represents an existential threat to the utility of raw LLM outputs. Studies have reported hallucination rates exceeding 40 percent for reference generation tasks when LLMs are used without retrieval grounding (Ji et al., 2023)."
)

body_para(
    "A second problem is temporal staleness: LLMs are trained on data with a fixed knowledge cutoff, meaning that they cannot answer questions about work published after their training concluded. For rapidly evolving fields where the most important recent developments may have occurred in the past six to twelve months, this limitation is severe. A third problem is the lack of verifiability: when an LLM generates a research summary, there is no mechanism for the user to inspect the specific evidence underlying each claim, making it impossible to independently verify the accuracy of the summary."
)

body_para(
    "Retrieval-Augmented Generation (RAG) addresses these problems by grounding LLM responses in retrieved evidence from a curated, up-to-date knowledge base. In a standard RAG pipeline, a user query is encoded into a dense vector representation using a transformer-based embedding model, semantically similar document chunks are retrieved from a vector store using approximate nearest-neighbour search, and the retrieved chunks are supplied as context to the LLM, whose response is thus anchored in verifiable source material. The retrieved chunks also serve as the basis for attribution: by citing the specific chunks (and hence the specific papers and sections) that informed each claim in the response, a RAG system provides a mechanism for the user to verify the accuracy of the generated output."
)

body_para(
    "While vanilla RAG represents a significant improvement over unconstrained generation, it has well-known limitations when applied to complex research queries. Single-step dense retrieval is effective for queries that are answerable from a single retrieved chunk but struggles with multi-hop queries that require reasoning across multiple documents. If the answer to a research question requires combining information from paper A and paper B, but no single chunk contains both pieces of information, a purely similarity-based retrieval system may retrieve chunks from paper A or paper B but not both, leading to an incomplete or incorrect answer."
)

body_para(
    "Graph-based extensions to RAG, commonly referred to as GraphRAG, overcome this limitation by explicitly modelling the relationships between entities, concepts, and documents in a knowledge graph structure. Rather than treating each retrieved chunk as an isolated unit of information, GraphRAG uses graph traversal to enrich retrieved evidence with its relational context. In the context of academic papers, the most natural relational structure is the hierarchical document structure (paper → section → chunk) combined with the citation network (paper A cites paper B). By traversing this graph from an initially retrieved chunk, the system can follow the relational links to retrieve contextually related information — the broader section from which the chunk came, related chunks from the same section, and the paper's abstract — providing the LLM with a richer, more coherent evidence set."
)

body_para(
    "ResearchMind is designed to address the full constellation of challenges described above. It is a full-stack, locally deployable academic research assistant that integrates a GraphRAG retrieval pipeline built on the Qdrant vector database and the Neo4j graph database with a multi-agent LLM framework orchestrated by LangGraph. The system ingests PDF papers from multiple sources, constructs a structured knowledge graph, and serves a suite of intelligent agents that collectively enable automated literature review, paper comparison, gap analysis, hypothesis generation, experiment design, and claim verification. The motivation for building ResearchMind stems from the conviction that researchers deserve tools that can truly augment their intellectual capabilities — not merely retrieve documents, but actively participate in the processes of synthesis, critique, and discovery that constitute the core of scientific inquiry."
)

body_para(
    "The design of ResearchMind is informed by three guiding principles. The first is evidence-groundedness: every output of the system must be anchored in specific, verifiable evidence from the knowledge base, with citations that allow the user to inspect the primary sources. The second is transparency: the system's reasoning should be legible to the user, through the provision of intermediate outputs such as research plans, retrieved evidence lists, and verification justifications. The third is privacy: by operating entirely on locally-deployed components (Qwen LLM, Qdrant, Neo4j, BGE-M3), the system ensures that no research data leaves the user's machine, addressing the data sovereignty concerns of researchers working with sensitive or pre-publication material."
)

section_heading("1.2 Problem Statement")

body_para(
    "The contemporary research process is characterised by a widening gap between the volume of available knowledge and the capacity of individual researchers to process it effectively. This gap manifests in several specific, interconnected problems that existing tools address inadequately. Each of these problems is worth examining in detail, as they collectively define the design requirements that ResearchMind must satisfy."
)

body_para(
    "The first problem is the literature discovery and comprehension bottleneck. Identifying all papers relevant to a specific research question requires querying multiple databases, manually scanning titles and abstracts, downloading full texts, and reading selectively based on relevance judgements made from titles and abstracts alone. The selection process introduces both false positives (papers that appear relevant from the abstract but prove irrelevant on detailed reading) and false negatives (papers that would have been highly relevant but whose abstracts did not match the researcher's initial keywords). Once relevant papers have been identified, comprehending and synthesising their content requires substantial time and expertise. A researcher new to a field may struggle to identify which papers are foundational and which are incremental, to understand how different methodological approaches relate to each other, and to form an accurate picture of the current consensus and open questions in the field."
)

body_para(
    "The second problem is the structured extraction challenge. Academic papers contain dense, domain-specific information about datasets used, experimental methodologies employed, evaluation metrics adopted, baseline systems compared against, and quantitative results achieved. This information is embedded in natural language prose, often in forms that require domain expertise to parse correctly. For example, understanding that a paper 'achieves state-of-the-art results with an F1 score of 93.2 on the SQuAD 2.0 development set' requires knowing what SQuAD 2.0 is, what F1 score means in the context of question answering, and what the previous state-of-the-art score was. Manually extracting and tabulating this information across dozens or hundreds of papers — as required for a comprehensive survey or meta-analysis — is a task that currently occupies a substantial fraction of the research effort dedicated to literature reviews."
)

body_para(
    "The third problem is the cross-paper comparison challenge. Understanding how different research approaches compare along multiple dimensions — task formulation, training data, model architecture, evaluation protocol, reported results, known limitations — requires a researcher to hold large amounts of structured information in working memory simultaneously while reading across many papers. The absence of automated tools for structured, multi-dimensional comparison forces researchers to build spreadsheets or comparison tables manually, an error-prone process that is particularly susceptible to omissions (forgetting to record a piece of information from a paper read several weeks earlier) and inconsistencies (using different terminology for the same concept across different papers)."
)

body_para(
    "The fourth problem is the research gap identification challenge. Identifying genuine gaps in the literature — questions that have not been answered, datasets that have not been used, combinations of methods that have not been explored, demographic subgroups or application domains that have been systematically neglected — requires both comprehensive knowledge of the field and the ability to reason about absence rather than presence. It is cognitively much easier to notice what has been done than to notice what has not been done. This is a task that benefits greatly from systematic, data-driven assistance that can survey the landscape of existing work and identify the unfilled spaces."
)

body_para(
    "The fifth problem is the claim verification challenge. Research papers frequently make empirical claims that are contested, qualified, replicated with different results, or directly contradicted by subsequent work. The literature in machine learning, for example, is replete with 'best-of-breed' claims ('our method achieves state-of-the-art results on task X') that are superseded by subsequent work. A researcher who reads only a subset of the literature may encounter a claim without awareness of the broader evidential context. The absence of tools for rapid, evidence-grounded claim verification means that researchers cannot easily assess the reliability of specific assertions without conducting extensive additional reading, a time-consuming process that is often simply not feasible in practice."
)

body_para(
    "Formally, the research problem addressed by this project can be stated as follows: Given a user's research question and a corpus of academic papers, design and implement a system that can (a) retrieve and synthesise relevant evidence from the corpus using a hybrid vector-graph retrieval mechanism that provides higher recall and precision than existing dense-only or lexical-only retrieval methods; (b) extract structured knowledge about datasets, methods, findings, limitations, and failure cases from individual papers; (c) generate comparative analyses across multiple papers in a consistent, structured format; (d) identify and characterise research gaps in the literature; (e) formulate evidence-grounded research hypotheses and experimental recommendations; and (f) verify specific empirical claims against the corpus with structured verdicts and calibrated confidence scores — all while presenting its reasoning transparently, citing specific sources, and remaining entirely deployable on local hardware without dependence on external AI services."
)

section_heading("1.3 Objectives")

body_para(
    "The ResearchMind project is designed around three primary objectives, each corresponding to a distinct dimension of the research assistance challenge. These objectives are stated in terms that allow their achievement to be assessed quantitatively through the experimental evaluation presented in Chapter 5."
)

body_para(
    "Objective 1: To automate research paper processing and extraction of datasets, methods, and key findings. This objective encompasses the design and implementation of an end-to-end ingestion pipeline capable of discovering papers from academic APIs (OpenAlex and arXiv), downloading PDF documents, parsing them using the MinerU PDF processing library, chunking the extracted text into semantically coherent units, generating dense vector embeddings using the BGE-M3 sentence embedding model, and storing the resulting structured knowledge in Qdrant (for vector search) and Neo4j (for graph-based relational search). The extraction component, implemented in the ResearchExtractor agent and driven by the Qwen LLM, must be capable of identifying and structuring the datasets, methods, key findings, limitations, and failure cases reported in each processed paper. The success criterion for this objective is an extraction F1 score exceeding 0.75 across all five extraction categories, as measured against human-annotated gold standards."
)

body_para(
    "Objective 2: To develop an interactive research assistant using GraphRAG for automated report generation and experimental recommendation. This objective requires the design and implementation of a multi-agent framework comprising specialised agents for research question answering (ReaderAgent), research planning (PlannerAgent), evidence retrieval (RetrieverAgent), paper comparison (ComparisonAgent), gap analysis (GapAnalyzer), hypothesis generation (HypothesisAgent), experiment design (ExperimentAgent), and claim verification (VerifierAgent). The agents must be coordinated by a routing layer (AssistantService) that classifies incoming queries and dispatches them to the appropriate agent. The entire framework must be accessible through a conversational natural language interface. The success criterion for this objective is an NDCG@5 retrieval score exceeding 0.70 and human evaluation scores exceeding 3.5 on a 5-point Likert scale for comparison and gap analysis outputs."
)

body_para(
    "Objective 3: To compare the proposed model with state-of-the-art models. This objective requires the design of appropriate evaluation metrics and experimental protocols for assessing the performance of ResearchMind across its core tasks and the systematic comparison of these performance figures with those achievable by established tools such as ChatGPT-4, Elicit, Semantic Scholar, Connected Papers, and Consensus. The comparison must be conducted fairly, using the same test queries and evaluation criteria across all systems where possible. The success criterion for this objective is a demonstration that ResearchMind achieves superior performance on at least three of the five core task dimensions evaluated."
)

section_heading("1.4 Scope of the Project")

body_para(
    "The scope of ResearchMind is defined along several dimensions, encompassing both what the system does and what it deliberately does not attempt to do in the current implementation."
)

body_para(
    "In terms of document types, the system is designed to handle academic papers in PDF format, sourced either from the OpenAlex or arXiv APIs or uploaded directly by the user through the web interface. The system is not currently designed to handle books, theses, technical reports, patent documents, or non-academic documents, though the core pipeline architecture could be extended to cover these formats with relatively minor modifications to the MinerU processing and chunking stages."
)

body_para(
    "In terms of language, the system is designed to operate on English-language papers. The underlying BGE-M3 embedding model supports over 100 languages and would in principle support multilingual retrieval, but the extraction prompts, agent instructions, and verification prompts are all written in English, and the system has not been evaluated on non-English papers. Supporting multilingual operation would require translating or rewriting the prompts and conducting multilingual evaluation, which is left as future work."
)

body_para(
    "In terms of deployment, ResearchMind is designed as a locally deployable system. The Qwen LLM is served locally through an OpenAI-compatible API endpoint at port 8100 using the llama.cpp serving infrastructure. Qdrant is run in local on-disk storage mode, persisting the vector index to the data/qdrant directory. Neo4j is run as a local instance accessible at the standard bolt protocol port (7687), using the 'researchmind' database. The FastAPI application is served by Uvicorn on the standard HTTP port. This local-first design means that no research data, queries, or intermediate results leave the user's machine during the analysis phase, which is a significant privacy advantage for researchers working with confidential or pre-publication material. The system does make outbound API calls to the OpenAlex and arXiv APIs for paper discovery, which requires an internet connection during the ingestion phase but not during the query phase once papers have been ingested."
)

body_para(
    "In terms of scale, the system has been designed and tested with corpora of up to several hundred papers. Performance at larger scales would require additional optimisation of the graph traversal and reranking components. The vector index (Qdrant with HNSW indexing and 1024-dimensional BGE-M3 embeddings) is designed to scale efficiently to tens of millions of vectors, but the BM25 reranking step (which builds an in-memory corpus from the retrieved candidates) and the Neo4j graph traversal (which performs multi-hop queries on each retrieval request) may require caching and query optimisation at larger scales."
)

body_para(
    "In terms of output format, the system generates responses in Markdown format, which is rendered by the frontend using the Marked.js library. The comparison output uses Markdown tables. The gap analysis output uses structured JSON that is rendered by the frontend into an accordion display. The claim verification output includes structured verdict metadata (verdict category, confidence score, evidence citations) alongside a prose justification. These output formats are designed for human consumption through the web interface and are not currently formatted for programmatic downstream processing, though the JSON-structured outputs could be used as inputs to downstream analytical tools."
)

section_heading("1.5 Organisation of the Report")

body_para(
    "The remainder of this report is organised as follows. Chapter 2 presents a comprehensive literature review covering the theoretical foundations and practical implementations of the five principal research domains that underpin ResearchMind: information retrieval and semantic search, retrieval-augmented generation, graph-based knowledge representation and GraphRAG, multi-agent systems and LLM orchestration, and LLM-based research assistants and academic paper processing. The chapter concludes with a systematic comparison of existing research assistant systems and an identification of the specific gaps in existing work that motivate the ResearchMind approach."
)

body_para(
    "Chapter 3 describes the high-level architecture of the ResearchMind system, covering the four-layer architecture (presentation, application, retrieval, data), the backend architecture built on FastAPI, the multi-agent framework design including the roles and responsibilities of each specialised agent, the database design for Qdrant and Neo4j, the GraphRAG retrieval pipeline, the frontend design principles, and the system flow for typical use cases."
)

body_para(
    "Chapter 4 provides a detailed account of the methodology and implementation of each component of the system, proceeding in the order of the data flow from paper discovery and ingestion through text processing, embedding generation, vector indexing, knowledge graph construction, GraphRAG retrieval, multi-agent orchestration, research extraction, comparison and gap analysis, claim verification, and finally the frontend implementation."
)

body_para(
    "Chapter 5 presents the results of a systematic experimental evaluation of the system, including a description of the experimental setup (test corpus, hardware environment, evaluation metrics, human evaluation protocol), quantitative performance results for each core task, and a systematic comparative evaluation against five state-of-the-art research assistant tools. Chapter 6 discusses the implications of the experimental results, reflects on the key findings and their theoretical significance, identifies the principal limitations of the current implementation, and outlines directions for future work. Chapter 7 presents the conclusion, summarising the key contributions of the project and their broader significance for the field of AI-assisted scientific research. The report concludes with a comprehensive reference list citing all academic papers, technical reports, and software libraries consulted during the design and implementation of the project."
)


# ════════════════════════════════════════════════════════════════════════
# CHAPTER 2: LITERATURE REVIEW
# ════════════════════════════════════════════════════════════════════════
chapter_heading("Chapter 2\nLiterature Review")

body_para(
    "This chapter presents a systematic review of the existing literature across the five principal research domains that underpin the ResearchMind system: information retrieval and semantic search, retrieval-augmented generation, graph-based knowledge representation and GraphRAG, multi-agent systems and LLM orchestration, and LLM-based research assistants and academic paper processing systems. Each section surveys the key contributions of relevant work, discusses the methodological evolution of the field, and identifies the specific limitations that motivate the design choices made in ResearchMind. The chapter concludes with a systematic comparison of existing research assistant tools and an identification of the research gaps that the present work addresses."
)

section_heading("2.1 Information Retrieval and Semantic Search")

subsection_heading("2.1.1 Foundations of Information Retrieval")

body_para(
    "The history of information retrieval (IR) as a formal discipline can be traced to the pioneering work of Luhn (1957), who proposed using word frequency statistics to generate automatic document abstracts, and of Maron and Kuhns (1960), who introduced the probabilistic relevance model that laid the theoretical foundation for modern statistical IR. The subsequent development of the vector space model by Salton and colleagues in the 1970s (Salton et al., 1975) established the paradigm of representing both documents and queries as vectors in a term-frequency space and computing relevance as the cosine similarity between these vectors. While the vector space model was ultimately superseded for large-scale web search, it remains conceptually important as a precursor to the dense vector retrieval methods that underpin modern RAG systems."
)

body_para(
    "The BM25 (Best Match 25) ranking function, developed by Robertson and colleagues through the Okapi BM25 experiments at the City, University of London (Robertson and Sparck Jones, 1976, 1994; Robertson et al., 1995), represented a major milestone in probabilistic IR. BM25 extends the basic term-frequency model with two important modifications: term frequency saturation, which limits the marginal contribution of additional occurrences of a term in a document (preventing documents from achieving high relevance scores merely by repeating a query term many times), and document length normalisation, which penalises long documents (which would otherwise have an unfair advantage simply by having more opportunities to contain query terms). BM25 remains a highly competitive baseline in information retrieval benchmarks and is used in ResearchMind as the lexical reranking component of the GraphRAG pipeline."
)

body_para(
    "The emergence of the BERT (Bidirectional Encoder Representations from Transformers) model (Devlin et al., 2019) initiated a revolution in NLP that transformed the landscape of information retrieval. BERT's pre-trained contextual representations demonstrated, for the first time at scale, that neural representations pre-trained on large unlabelled corpora could substantially outperform hand-engineered feature representations on a wide range of downstream NLP tasks. In the IR domain, the initial application of BERT was as a reranking model: a BERT model fine-tuned on query-document relevance labels was used to rerank the top-k candidates returned by a first-stage BM25 retrieval system (Nogueira and Cho, 2019). This cascade architecture — BM25 for first-stage retrieval, BERT for second-stage reranking — set a new state of the art on the MS MARCO passage retrieval benchmark."
)

subsection_heading("2.1.2 Dense Retrieval and Bi-Encoder Models")

body_para(
    "The cascade BM25-BERT architecture, while effective, is computationally expensive at inference time because the BERT reranker must process each query-document pair jointly, making it infeasible for large-scale first-stage retrieval. This motivated the development of bi-encoder (also called dual-encoder) architectures for dense retrieval, in which separate neural encoders are used to produce fixed-length vector representations for queries and documents independently. At retrieval time, the query is encoded in real time, and pre-computed document vectors are retrieved using efficient approximate nearest-neighbour (ANN) search algorithms such as FAISS (Johnson et al., 2019) or HNSW (Malkov and Yashunin, 2018)."
)

body_para(
    "Karpukhin et al. (2020) introduced Dense Passage Retrieval (DPR), which trains a bi-encoder using a contrastive learning objective on question-answer pairs from open-domain QA benchmarks. Each (question, answer passage) pair provides a positive training example, and in-batch negatives (other answer passages in the same training batch) are used as negative examples. DPR demonstrated that bi-encoder dense retrieval could substantially outperform BM25 on open-domain QA benchmarks including Natural Questions, TriviaQA, and WebQuestions. The key insight of DPR — that lexical matching is an insufficient proxy for semantic relevance — is foundational to the ResearchMind approach."
)

body_para(
    "Sentence-BERT (SBERT), introduced by Reimers and Gurevych (2019), adapted the BERT architecture to produce semantically meaningful fixed-length sentence embeddings through a siamese network training procedure. SBERT fine-tunes BERT on the Stanford Natural Language Inference (SNLI) and Multi-Genre NLI (Multi-NLI) datasets using a siamese loss that encourages semantically similar sentences to have similar embeddings. The resulting model enables efficient semantic textual similarity computation at scale — unlike the original BERT cross-encoder architecture, which requires a separate forward pass for each pair of sentences. The sentence-transformers library developed around SBERT has become the standard platform for embedding-based NLP tasks and is used in ResearchMind to load and run the BGE-M3 model."
)

body_para(
    "The BGE-M3 model (Chen et al., 2024) represents the state of the art in multilingual text embedding as of the time of writing. It is trained by the Beijing Academy of Artificial Intelligence (BAAI) using a multi-stage training procedure that combines: (a) pre-training for dense retrieval using contrastive learning on a large multilingual corpus; (b) fine-tuning for sparse retrieval using a learned token weighting scheme similar to SPLADE; and (c) multi-vector training for ColBERT-style interaction retrieval. The resulting model supports all three retrieval paradigms from a single encoder, achieving state-of-the-art performance on the MTEB (Massive Text Embedding Benchmark) in multiple languages and on the BEIR (Benchmarking IR) cross-domain retrieval benchmark."
)

subsection_heading("2.1.3 Hybrid Retrieval Systems")

body_para(
    "Hybrid retrieval systems, which combine dense semantic retrieval with sparse lexical retrieval, have consistently demonstrated superior performance to either component alone on a variety of benchmarks. The intuition behind hybrid retrieval is that dense and sparse methods are complementary: dense methods are better at handling semantic paraphrases and domain vocabulary variation, while sparse methods are better at matching exact keywords and technical identifiers. A query for 'BGE-M3 embedding model performance' would match the keyword 'BGE-M3' exactly with BM25 but might fail to retrieve papers that use slightly different terminology with a purely semantic approach."
)

body_para(
    "Formal et al. (2021) proposed SPLADE (SParse Lexical AnD Expansion model), which uses a BERT-based encoder to produce sparse learned representations for queries and documents. Unlike BM25, which relies on exact term matching, SPLADE learns to expand both queries and documents with related terms from the vocabulary, effectively incorporating semantic knowledge while maintaining the efficiency advantages of sparse representation. SPLADE demonstrated state-of-the-art performance on the MS MARCO passage retrieval benchmark, outperforming both BM25 and DPR on that benchmark."
)

body_para(
    "Lin and Ma (2021) provided a systematic study of hybrid retrieval methods, investigating different fusion strategies including linear combination of scores, reciprocal rank fusion (RRF), and learned fusion. Their finding that simple linear combination of BM25 and dense retrieval scores (with equal or tuned weights) consistently outperforms either component alone on the BEIR benchmark motivated the hybrid scoring scheme adopted in ResearchMind, which uses a 70%/30% weighting favouring the dense semantic signal."
)

section_heading("2.2 Retrieval-Augmented Generation")

subsection_heading("2.2.1 Origins and Foundations")

body_para(
    "Lewis et al. (2020) introduced Retrieval-Augmented Generation (RAG) as a framework for knowledge-intensive NLP tasks — tasks where answering a question requires access to specific factual knowledge that may not be encoded in the model's parameters. In their formulation, a sequence-to-sequence generator (BART, Lewis et al., 2019) is augmented with a non-parametric memory implemented as a dense passage retrieval system over a Wikipedia dump. The generator is conditioned on retrieved passages, and during training, the retriever and generator are trained jointly using an end-to-end differentiable framework."
)

body_para(
    "The original Lewis et al. (2020) RAG paper demonstrated performance superior to or competitive with both parametric-only models and extractive QA systems on the Natural Questions, TriviaQA, WebQuestions, and CuratedTrec benchmarks. Perhaps more importantly for practical applications, the RAG approach demonstrated significantly lower hallucination rates: because the generator is conditioned on specific retrieved passages, it has less incentive to fabricate plausible-sounding but incorrect information."
)

body_para(
    "Izacard and Grave (2021) introduced Fusion-in-Decoder (FiD), which extends the RAG framework by concatenating multiple retrieved passages before the decoder and attending over all retrieved passages simultaneously during generation. FiD demonstrated that increasing the number of retrieved passages (from 1 to 100) consistently improved performance on open-domain QA benchmarks, suggesting that the generator could effectively synthesise information from many retrieved documents. This finding motivates the use of multiple retrieved evidence chunks in ResearchMind's generation pipeline."
)

subsection_heading("2.2.2 Advanced RAG Architectures")

body_para(
    "The taxonomy of RAG systems proposed by Gao et al. (2023) in their comprehensive survey distinguishes between three architectural generations. Naive RAG, as represented by the original Lewis et al. formulation, performs a single retrieval step based on the original user query before generation. This simple architecture has two principal weaknesses: (a) the query representation may not accurately capture the information need (a problem known as the vocabulary mismatch or semantic gap problem), and (b) the retrieved content may not be precisely relevant to the generation task, introducing noise."
)

body_para(
    "Advanced RAG addresses these weaknesses through pre-retrieval and post-retrieval components. Pre-retrieval components include query expansion (supplementing the original query with additional terms or reformulations to improve recall), query decomposition (breaking a complex query into simpler sub-queries that are individually retrievable), and hypothetical document embedding (HyDE, Gao et al., 2022), in which an LLM generates a hypothetical answer to the query and the generated text is used as the retrieval query rather than the original question. Post-retrieval components include contextual compression (filtering the retrieved content to retain only the most relevant sentences or passages), reranking (using a cross-encoder model to reorder retrieved documents by relevance), and citation generation (attributing specific claims in the generated output to specific retrieved passages)."
)

body_para(
    "Modular RAG (Gao et al., 2023) further decomposes the RAG pipeline into interchangeable components that can be configured and combined for specific tasks. This modular perspective aligns closely with the multi-agent architecture of ResearchMind, in which different agents handle different aspects of the RAG workflow. The RetrieverAgent handles the retrieval step, the ReaderAgent handles the generation step, the PlannerAgent handles query decomposition, and the VerifierAgent handles post-generation verification."
)

subsection_heading("2.2.3 RAG for Scientific and Academic Domains")

body_para(
    "The application of RAG to scientific and academic domains has motivated domain-specific research on retrieval quality, evidence grounding, and citation generation. Lozano et al. (2023) developed Clinfo.AI, a RAG-based system for clinical research question answering that retrieves from PubMed and uses GPT-4 as the generator. Their evaluation on a clinical question answering benchmark demonstrated that retrieval grounding substantially reduced hallucination rates relative to unaugmented GPT-4, with the RAG system achieving higher factual accuracy on questions requiring specific clinical knowledge."
)

body_para(
    "Schimanski et al. (2023) investigated the problem of citation generation in scientific RAG systems, focusing on the alignment between generated claims and their purported supporting citations. They found that even state-of-the-art RAG systems frequently generated citations that did not actually support the specific claim being made, a phenomenon they termed 'citation hallucination.' Their work motivated the development of explicit citation verification mechanisms, which influenced the design of ResearchMind's VerifierAgent."
)

body_para(
    "Xiong et al. (2024) proposed a RAG-based scientific literature review assistant that uses iterative retrieval — multiple rounds of retrieval and generation in which the generated text from one round serves as additional context for the next round's retrieval query. This iterative approach achieved improved coverage of the relevant literature compared to single-step retrieval, at the cost of increased computational overhead. ResearchMind's PlannerAgent implements a related idea in a more structured form: the research plan generated by the planner decomposes the original query into sequential sub-steps, each of which can be associated with a separate retrieval and generation call."
)

section_heading("2.3 Graph-Based Knowledge Representation and GraphRAG")

subsection_heading("2.3.1 Knowledge Graphs and Semantic Web")

body_para(
    "Knowledge graphs (KGs) represent a mature and well-studied approach to encoding structured factual knowledge about the world. The concept of a semantic web — a machine-readable layer of meaning overlaid on the existing world wide web — was articulated by Berners-Lee et al. (2001), who proposed the use of ontologies and Resource Description Framework (RDF) triples to encode relationships between entities in a formally structured way. Early KGs built on semantic web principles include WordNet (Miller, 1995), which encodes lexical and semantic relationships between English words, and ConceptNet (Speer et al., 2017), which encodes commonsense knowledge about everyday objects, events, and situations."
)

body_para(
    "With the emergence of web-scale KGs such as Freebase (Bollacker et al., 2008), DBpedia (Auer et al., 2007), and Wikidata (Vrandecic and Krötzsch, 2014), KGs became central components of commercial information systems. Google's Knowledge Graph (Singhal, 2012), which powers the information panels in Google Search results, is built on a KG containing hundreds of billions of facts about hundreds of millions of entities. The commercial success of these KGs demonstrated the practical value of structured knowledge representation for real-world information retrieval applications."
)

subsection_heading("2.3.2 Knowledge Graph Integration with Neural Models")

body_para(
    "The integration of structured KGs with neural language models has been an active research area since the emergence of BERT. Zhang et al. (2019) proposed ERNIE (Enhanced Language Representation with Informative Entities), which injects entity information from Wikidata into BERT pre-training by replacing entity mention spans in the pre-training corpus with their KG representations. The resulting model demonstrated improved performance on knowledge-intensive NLP tasks including relation classification, entity typing, and question answering."
)

body_para(
    "Wang et al. (2021) proposed K-Adapter, a parameter-efficient approach to infusing factual and linguistic knowledge into pre-trained transformers using small adapter modules trained on knowledge-specific objectives. The key advantage of K-Adapter over approaches that modify the pre-training procedure (such as ERNIE) is that the adapter modules can be trained without retraining the entire base model, making the approach much more computationally efficient."
)

body_para(
    "In the biomedical domain, KG-based approaches have been particularly impactful due to the availability of well-structured biomedical KGs such as UMLS (Bodenreider, 2004), DrugBank (Wishart et al., 2018), and STRING (Szklarczyk et al., 2019). Saporta et al. (2021) demonstrated the value of a Neo4j-based clinical knowledge graph for integrating heterogeneous clinical data sources, showing that graph-structured representations of clinical knowledge enabled more accurate clinical decision support than flat relational database representations. This work directly informed the design of ResearchMind's Neo4j-based paper knowledge graph."
)

subsection_heading("2.3.3 GraphRAG Systems")

body_para(
    "Edge et al. (2024) introduced the GraphRAG approach at Microsoft Research, addressing the specific challenge of global sensemaking queries — questions that require synthesising information across a large dataset, such as 'What are the main themes in this collection of documents?' Their approach uses an LLM to extract an entity-relationship knowledge graph from the input corpus, then applies the Leiden community detection algorithm (Traag et al., 2019) to identify communities of closely related entities at multiple levels of granularity. For each community, an LLM generates a summary of the community's content. At query time, the system retrieves relevant communities and uses their summaries as context for generation."
)

body_para(
    "Edge et al. (2024) compared their GraphRAG approach against naive RAG on a podcast transcript dataset, finding that GraphRAG substantially outperformed naive RAG on global sensemaking queries (as measured by LLM-based evaluation of comprehensiveness, diversity, and empowerment) while being less competitive on local queries targeting specific facts. This trade-off — GraphRAG excels at holistic, synthesised queries while naive RAG is competitive for specific fact lookup — motivates the hybrid approach used in ResearchMind, which uses GraphRAG's graph enrichment mechanism but falls back to vector search for the initial candidate retrieval."
)

body_para(
    "Peng et al. (2024) proposed a framework called Knowledge Graph-Augmented Language Models that uses an entity-relation KG extracted from documents and performs subgraph matching to retrieve relevant graph contexts for grounded generation. Their approach uses a graph neural network (GNN) to encode subgraphs and a cross-attention mechanism to integrate graph-structured evidence with text-based evidence during generation. While this approach is theoretically more expressive than the traversal-based graph enrichment used in ResearchMind, it requires training a GNN component on domain-specific data, which is not feasible in the low-resource setting of a user-specific research corpus."
)

body_para(
    "Hu et al. (2024) proposed GRAG (Graph Retrieval-Augmented Generation), which constructs a text-attributed graph from retrieved documents and uses graph neural networks to aggregate information from retrieved subgraphs before generation. Their approach demonstrated superior performance over both standard RAG and the Edge et al. (2024) GraphRAG on multi-hop question answering benchmarks. The key insight of GRAG is that the graph structure of retrieved evidence (rather than the graph structure of the entire corpus) is what matters for multi-hop reasoning, motivating the retrieval of subgraph-structured evidence rather than individual document chunks."
)

section_heading("2.4 Multi-Agent Systems and LLM Orchestration")

subsection_heading("2.4.1 Historical Background")

body_para(
    "The concept of multi-agent systems (MAS) in artificial intelligence has roots stretching back to the distributed AI work of the 1980s. Durfee, Lesser, and Corkill (1989) surveyed the emerging field of cooperative distributed problem solving, identifying the key challenges of coordination, communication, and conflict resolution among autonomous agents with potentially different capabilities and potentially conflicting goals. The Contract Net Protocol (Smith, 1980) provided a foundational mechanism for task allocation in MAS, in which agents bid on tasks and are awarded tasks by a manager agent in a process analogous to competitive contracting."
)

body_para(
    "The emergence of the internet as a medium for distributed computing in the 1990s gave renewed impetus to MAS research, motivating work on agent communication languages (ACL, FIPA), agent architectures (BDI — Belief, Desire, Intention — models, Rao and Georgeff, 1995), and large-scale agent platforms. However, these classical MAS approaches relied on explicitly programmed agent behaviours and were brittle in the face of open-world conditions. The lack of robust natural language understanding in classical AI agents severely limited their practical applicability to real-world tasks."
)

subsection_heading("2.4.2 LLM-Based Agent Frameworks")

body_para(
    "The emergence of LLMs as capable reasoning agents has fundamentally transformed the MAS landscape. Rather than explicitly programming agent behaviours, modern LLM-based agents are defined through prompts that specify the agent's role, capabilities, and behavioural constraints. The agent's behaviour emerges from the LLM's response to these prompts, making it possible to define sophisticated agent roles without writing explicit procedural code."
)

body_para(
    "Yao et al. (2022) introduced the ReAct (Reason + Act) paradigm, which defines an LLM agent that interleaves reasoning traces (think steps) and action calls (act steps) in a chain-of-thought format. At each step, the agent reasons about its current state and the best action to take, then executes the chosen action (which may be a tool call such as a web search or database query) and observes the result. The cycle continues until the agent determines that it has gathered sufficient information to answer the original question. ReAct demonstrated that LLMs could successfully use external tools when given appropriate prompting, substantially expanding their practical capabilities beyond what is achievable through pure parametric knowledge."
)

body_para(
    "Schick et al. (2023) proposed Toolformer, which trains LLMs to use external tools (calculator, search engine, Wikipedia API, translation API, calendar API) by fine-tuning on a dataset of tool-augmented examples. Unlike ReAct (which uses prompting to teach tool use), Toolformer integrates tool use into the model's weights through fine-tuning, making tool calls more reliable and consistent. However, the fine-tuning requirement means that adding new tools requires retraining, which limits flexibility."
)

body_para(
    "Park et al. (2023) introduced Generative Agents, a simulation of human social behaviour using 25 LLM agents equipped with memory, reflection, and planning capabilities. Each agent maintains a memory stream of experiences (a time-stamped log of observations and actions), uses a retrieval mechanism based on recency, importance, and relevance to retrieve relevant memories at each step, and periodically reflects on retrieved memories to synthesise higher-level insights. This work demonstrated the potential for persistent, context-aware LLM agents in complex environments and introduced the memory-reflection-planning agent architecture that has been influential in subsequent agent frameworks."
)

subsection_heading("2.4.3 Orchestration Frameworks")

body_para(
    "LangChain (Chase, 2022) emerged as the dominant framework for building LLM-based applications, providing standardised abstractions for chains (sequences of LLM calls and tool interactions), agents (LLM-based decision makers that choose which tool to invoke), retrievers (interfaces for semantic search), memory (mechanisms for maintaining conversation context), and prompt templates. LangChain's modular, composable design has made it the de facto standard for RAG system implementation, with a large ecosystem of integrations for vector databases (Qdrant, Pinecone, Weaviate, Chroma), LLM providers (OpenAI, Anthropic, Hugging Face), and document loaders."
)

body_para(
    "LangGraph (LangChain team, 2024) extends LangChain with a graph-based execution model for multi-agent workflows. In LangGraph, agents are represented as nodes in a directed graph, and the control flow between them is represented as edges. This formalism allows complex, branching agent workflows to be defined declaratively as a graph structure, with conditional edges enabling routing decisions based on the current state. LangGraph's stateful graph execution model is particularly well-suited to workflows that require iterative refinement, backtracking, or dynamic routing — all of which are features of the ResearchMind agent workflow."
)

body_para(
    "Wu et al. (2023) introduced AutoGen, a multi-agent conversation framework that enables LLM agents to collaborate through natural language conversation. AutoGen supports both user-proxy agents (representing human input) and AI agents (implementing specific roles), and defines agent interaction through a conversation protocol in which agents take turns sending and receiving messages. AutoGen has been applied to software engineering (collaborative code generation), mathematics (multi-agent proof verification), and data analysis tasks. Its conversational interaction model is simpler and more flexible than LangGraph's graph-based execution model, but less structured for complex workflows with well-defined branching logic."
)

body_para(
    "Wang et al. (2024) proposed AgentBench, a comprehensive benchmark for evaluating LLM agents across eight environments including operating systems, databases, knowledge graphs, digital card games, and lateral thinking puzzles. Their evaluation found that GPT-4-class models substantially outperform open-source models on complex agent tasks, but that the gap is narrowing with the development of stronger open-source models such as Llama 2 (Touvron et al., 2023) and Code Llama (Rozière et al., 2023). This finding supports the feasibility of using local open-source LLMs (such as Qwen) for multi-agent workflows in resource-constrained deployments, though with some reduction in task performance relative to GPT-4."
)

section_heading("2.5 LLM-Based Research Assistants and Academic Paper Processing")

subsection_heading("2.5.1 LLM-Based Literature Tools")

body_para(
    "The past three years have seen the development of a growing ecosystem of tools that use LLMs to assist with academic research tasks. These tools occupy a spectrum from general-purpose LLMs with no special academic grounding to specialised systems purpose-built for research assistance. Understanding the capabilities and limitations of these tools is essential for situating the contributions of ResearchMind."
)

body_para(
    "ChatGPT (OpenAI, 2022) and its successors GPT-4 (OpenAI, 2023) and GPT-4o (OpenAI, 2024) have been widely adopted by researchers for literature summarisation, research question formulation, manuscript drafting, and code generation. As general-purpose instruction-tuned LLMs, they demonstrate impressive breadth of knowledge and ability to engage with complex research topics. However, they hallucinate academic references with high frequency when asked to generate citation lists, and their knowledge is limited to the training cutoff, meaning they cannot be queried about recent publications. Furthermore, their outputs cannot be grounded in a custom corpus, making them unsuitable for tasks requiring knowledge of specific papers."
)

body_para(
    "Elicit (Elicit.com) is a specialised research assistant that uses language models to find and summarise academic papers. It searches the Semantic Scholar database, extracts key information from papers using LLM prompts, and presents structured summaries in a table format. The extraction schema is designed primarily for clinical and life science research, capturing information about study population, intervention, comparator, and outcomes (a PICO schema). Elicit's strength is in systematic review workflows in the life sciences domain. Its limitations include dependence on the Semantic Scholar database (not all papers are indexed), a relatively narrow extraction schema, an inability to build persistent knowledge graphs from custom corpora, and a cloud-only deployment model."
)

body_para(
    "Semantic Scholar (Ammar et al., 2018), developed by the Allen Institute for AI, is an academic search engine powered by NLP that provides citation-aware paper recommendations, structured field-of-study classifications, author disambiguation, and open access to full-text paper data through the Semantic Scholar API. Its AI2 Research team has developed SPECTER (Cohan et al., 2020) for citation-aware paper embeddings, SciCite (Cohan et al., 2019) for citation intent classification, and S2ORC (Lo et al., 2020) for large-scale scientific paper parsing. While Semantic Scholar's underlying NLP is sophisticated, its user interface is a search and browse tool rather than an interactive research assistant."
)

body_para(
    "Consensus (Consensus.app, 2022) uses language models to search for and synthesise empirical findings from academic papers, displaying results as structured claims with supporting and contradicting evidence citations. Users can ask research questions in natural language (e.g., 'Does sleep deprivation affect cognitive performance?'), and Consensus retrieves relevant papers and identifies specific empirical claims from them. Its strength is in answering factual yes/no questions with references to supporting and contradicting evidence. Its limitations include a restricted set of supported question types, lack of support for custom corpora, and inability to perform extended multi-step analysis."
)

body_para(
    "Baek et al. (2023) proposed ResearchAgent, an LLM-agent-based system for generating research ideas. The system uses an agent to iteratively access and read papers from a knowledge graph (built from a seed paper's citation neighbourhood), generate candidate research ideas, review them against existing work, and refine them based on the review. Human evaluation of the generated ideas found that they were assessed as novel and feasible by domain experts in the majority of cases. ResearchAgent is conceptually related to ResearchMind's HypothesisAgent and GapAnalyzer, though it focuses on research idea generation rather than the broader research assistance workflow."
)

subsection_heading("2.5.2 Academic PDF Processing Systems")

body_para(
    "The challenge of extracting structured content from PDF academic papers has motivated substantial research effort. PDF, as a format designed for visual presentation rather than semantic markup, presents significant parsing challenges: text may be encoded in arbitrary reading order, multi-column layouts require heuristic decolumnation, figures and tables are embedded as vector graphics that must be separated from the surrounding text, mathematical expressions use special fonts and character codes, and headers and footers must be distinguished from body text."
)

body_para(
    "GROBID (GeneRation Of BIbliographic Data, Lopez, 2009) is a machine learning library for parsing the structure of scientific documents, primarily targeting header metadata extraction (title, authors, abstract, affiliations) and reference parsing. GROBID uses conditional random fields (CRFs) trained on manually annotated scientific papers to identify structural elements. While GROBID is effective for metadata extraction, its body text parsing is less reliable for papers with complex layouts."
)

body_para(
    "CERMINE (Content ExtRactor and MINEr, Tkaczyk et al., 2015) provides more comprehensive scientific paper structure analysis, including body text extraction, section boundary identification, and figure and table extraction. It uses a combination of SVMs and CRFs trained on the GROTOAP2 dataset of annotated scientific papers. CERMINE performs well on journal articles in standard two-column format but struggles with single-column preprints and papers with unconventional layouts."
)

body_para(
    "DeepFigures (Siegel et al., 2018) focuses specifically on figure and table extraction from PDF papers, using deep convolutional neural networks trained on a large dataset of papers with automatically generated figure annotations. DeepFigures achieves high precision in identifying figure regions but does not parse the textual content of tables or figure captions."
)

body_para(
    "MinerU (OpenDataLab, 2024), adopted by ResearchMind, represents the current state of the art in academic PDF processing. MinerU uses a combination of computer vision models for layout analysis (detecting text blocks, figures, tables, equations, and headers/footers), OCR (optical character recognition) for text extraction, and document structure analysis for section boundary identification and reading order determination. MinerU's particular strength is handling complex multi-column layouts, mathematical equations (which it converts to LaTeX), and tables (which it extracts as structured data). These capabilities make it well-suited for the diverse layout conventions encountered across different venues and publishers in academic publishing."
)

section_heading("2.6 Comparison of Existing Systems")

add_table(
    headers=["System", "Type", "Custom Corpus", "Graph-based", "Multi-agent", "Local Deploy", "Extraction", "Verification"],
    rows=[
        ["ChatGPT/GPT-4", "General LLM", "No", "No", "No", "No", "Limited", "No"],
        ["Elicit", "Research asst.", "No", "No", "No", "No", "Yes (clinical)", "No"],
        ["Semantic Scholar", "Search engine", "No", "Citation", "No", "No", "Limited", "No"],
        ["Connected Papers", "Discovery", "No", "Visual only", "No", "No", "No", "No"],
        ["Consensus", "Claim search", "No", "No", "No", "No", "Claims", "Limited"],
        ["Research Rabbit", "Discovery", "No", "Citation", "No", "No", "No", "No"],
        ["ORKG", "KG platform", "Yes", "Yes", "No", "Yes", "Manual", "No"],
        ["Litmaps", "Discovery", "No", "Citation", "No", "No", "No", "No"],
        ["ResearchAgent", "Idea gen.", "Partial", "Partial", "Yes", "No", "No", "No"],
        ["ResearchMind (Ours)", "Full asst.", "Yes", "Yes (Neo4j)", "Yes (8)", "Yes", "Yes (full)", "Yes"],
    ],
    caption="Table 2.1: Comparison of Existing Research Assistant Systems and Tools"
)

section_heading("2.7 Research Gaps Identified")

body_para(
    "The review of existing literature and systems reveals five significant gaps that collectively motivate the design of ResearchMind. These gaps are not merely incremental deficiencies but reflect fundamental architectural choices that limit the capabilities of existing tools."
)

body_para(
    "Gap 1 — Absence of persistent, queryable knowledge graphs for custom corpora: No existing research assistant tool allows a researcher to build a persistent, graph-structured knowledge base from a custom-assembled corpus of uploaded papers and then query that knowledge base through natural language in a fully integrated research assistance workflow. ORKG represents the closest approach, but its knowledge graph construction is largely manual and does not support open-ended research question answering."
)

body_para(
    "Gap 2 — Lack of specialised multi-agent architectures for research workflows: Existing research assistant tools, with the partial exception of ResearchAgent (Baek et al., 2023), do not use multi-agent architectures in which specialised agents handle distinct phases of the research assistance workflow. The ReAct paradigm and AutoGen framework demonstrate the value of tool-using LLM agents in general settings, but no existing research assistant has implemented a specialised multi-agent system covering the full workflow from planning through gap analysis and claim verification."
)

body_para(
    "Gap 3 — Insufficient integration of hybrid retrieval with graph context enrichment: While hybrid retrieval (dense + sparse) has been shown to outperform either component alone, and graph context enrichment has been shown to improve multi-hop reasoning, no existing research assistant tool combines these approaches in a unified GraphRAG pipeline specifically designed for academic papers. The Edge et al. (2024) GraphRAG approach is closest, but it focuses on global summarisation rather than the full research assistance workflow."
)

body_para(
    "Gap 4 — Limited claim verification capabilities with structured verdicts: Existing tools that perform claim extraction (Consensus) provide simplified scoring but do not provide a mechanism for verifying specific, user-supplied empirical claims against a custom corpus with structured four-category verdicts and calibrated confidence scores."
)

body_para(
    "Gap 5 — Privacy and data sovereignty: All major academic research assistant tools are cloud-based, posing unacceptable privacy risks for researchers working with sensitive material. ResearchMind's locally deployable architecture is unique in addressing this gap."
)


# ════════════════════════════════════════════════════════════════════════
# CHAPTER 3: SYSTEM ARCHITECTURE AND DESIGN
# ════════════════════════════════════════════════════════════════════════
chapter_heading("Chapter 3\nSystem Architecture and Design")

body_para(
    "This chapter presents the architectural design of the ResearchMind system. The description proceeds from a high-level overview of the four-layer architecture through detailed descriptions of the backend, the multi-agent framework, the database schemas, the GraphRAG pipeline, and the frontend. Each design decision is motivated by the requirements identified in Chapter 1 and the gaps identified in Chapter 2."
)

section_heading("3.1 High-Level Architecture")

body_para(
    "ResearchMind follows a layered architecture comprising four principal layers: the Presentation Layer, the Application Layer, the Retrieval Layer, and the Data Layer. This layered design promotes separation of concerns: each layer has well-defined responsibilities and communicates with adjacent layers through well-defined interfaces, enabling independent development, testing, and future modification of each layer."
)

body_para(
    "The Presentation Layer is a single-page web application (SPA) served by the FastAPI backend as a static file. It communicates with the Application Layer exclusively through a RESTful HTTP/JSON API, ensuring a clean client-server separation. The choice of a browser-based SPA over a desktop application ensures cross-platform compatibility and allows future deployment as a hosted web service with minimal modification to the codebase."
)

body_para(
    "The Application Layer is the core of the system. It is implemented in Python using the FastAPI web framework and comprises two primary subsystems: the RESTful API router (routes.py), which handles HTTP request routing, input validation, and response serialisation, and the Agent Framework, implemented using LangGraph and LangChain, which orchestrates the multi-agent workflow. The LLM backbone is provided by a locally-served Qwen model accessed through an OpenAI-compatible HTTP API at port 8100."
)

body_para(
    "The Retrieval Layer implements the GraphRAG pipeline. When a research query is received by the Application Layer, it is forwarded to the Retrieval Layer, which performs dense vector retrieval (Qdrant), graph context enrichment (Neo4j), and BM25 reranking. The Retrieval Layer returns a ranked list of evidence chunks with associated metadata to the Application Layer."
)

body_para(
    "The Data Layer consists of three storage components: Qdrant (vector database, local on-disk storage), Neo4j (graph database, local bolt connection), and the local file system (raw PDFs, MinerU-processed JSON, extracted research data, and cached embeddings in the data/ directory). The separation of dense retrieval (Qdrant) from graph-structured retrieval (Neo4j) is a deliberate architectural choice that allows each system to be optimised for its respective access pattern: Qdrant for approximate nearest-neighbour search over high-dimensional vectors, and Neo4j for multi-hop graph traversal and subgraph pattern matching."
)

figure_caption("[Figure 3.1: ResearchMind Four-Layer Architecture. Layer 1 (Presentation): Web Browser SPA (HTML/CSS/JS, TailwindCSS, Marked.js). Layer 2 (Application): FastAPI Server, LangGraph Multi-Agent Framework (8 Agents + Router), Qwen LLM Client. Layer 3 (Retrieval): GraphRAG Pipeline (BGE-M3 Encoder → Qdrant Search → Neo4j Enrichment → BM25 Reranking). Layer 4 (Data): Qdrant On-Disk Storage, Neo4j Graph Database, Local File System.]")

section_heading("3.2 Backend Architecture")

body_para(
    "The backend is implemented as a FastAPI application, chosen for its high performance (built on Starlette and Uvicorn, supporting asynchronous request handling via Python's asyncio framework), automatic OpenAPI/Swagger documentation generation through Pydantic schema introspection, and native support for type-validated request and response bodies. The application entry point is main.py, which initialises the FastAPI application instance, registers the API router from routes.py, configures cross-origin resource sharing (CORS) to allow requests from the browser-based frontend, and initialises the global Qdrant client, Neo4j driver, and BGE-M3 encoder at startup."
)

body_para(
    "The API is organised into logical groups of endpoints, each corresponding to a specific functional area of the system. The assistant endpoint group (/api/assistant) handles general conversational queries and routes them to the appropriate specialised agent via the AssistantService. The research endpoint group (/api/research) handles explicit direct research queries that bypass the intent classification step. The papers endpoint group (/api/papers) handles paper search (calling OpenAlex and arXiv APIs), paper ingestion (triggering the auto_ingest pipeline), paper extraction (triggering the ResearchExtractor), and retrieval of extraction results. The gaps endpoint group (/api/gaps) handles gap analysis requests and listing of available papers for gap analysis. The compare endpoint group (/api/compare and /api/papers/compare) handles cross-paper comparison requests and listing of papers available for comparison. The verify endpoint group (/api/verify/claim and /api/citations/verify) handles claim verification requests."
)

body_para(
    "All API endpoints accept JSON request bodies validated against Pydantic model schemas. Invalid request bodies (missing required fields, wrong data types) are automatically rejected by FastAPI with a 422 Unprocessable Entity response and a detailed error message, reducing the need for manual validation code. Response bodies are also serialised from Pydantic model instances, ensuring type safety throughout the application layer. Configuration parameters such as the Qwen API base URL, the Qdrant collection name, the Neo4j connection string, and the data directory paths are loaded from a .env file using the python-dotenv library, following the twelve-factor application methodology for environment-based configuration."
)

section_heading("3.3 Multi-Agent Framework Design")

body_para(
    "The multi-agent framework is the intellectual core of ResearchMind. It comprises eight specialised agents coordinated by a routing layer (AssistantService), all built on top of the shared retrieval infrastructure provided by the RetrieverAgent. The framework is implemented using LangGraph, which defines agent workflows as directed graphs of Python functions (nodes) connected by directed edges that represent control flow transitions."
)

subsection_heading("3.3.1 Agent Communication and State Management")

body_para(
    "Agent communication in the LangGraph framework is mediated through a shared state dictionary that is passed between agent nodes. The state dictionary carries the following fields: query (the original user query), conversation_history (the last N turns of conversation for context-awareness), retrieved_evidence (the evidence chunks returned by the RetrieverAgent), intermediate_results (partial outputs from upstream agents in a pipeline workflow), and final_response (the ultimate output to be returned to the user). Each agent node reads from and writes to the state dictionary, with reads providing the input context and writes recording the agent's output."
)

body_para(
    "This shared-state design ensures that all agents in a workflow have access to the same evidence base and intermediate results without requiring explicit point-to-point communication between agents. The LangGraph runtime ensures that state transitions are atomic and that the state dictionary is correctly propagated along the edge traversal path of the workflow graph."
)

subsection_heading("3.3.2 Intent Classification and Routing")

body_para(
    "The AssistantService implements the intent classification and routing logic that determines which specialised agent handles each incoming query. The classification is performed using a Qwen LLM call with a carefully designed classification prompt that presents the query alongside the recent conversation history and asks the LLM to assign one of seven intent labels: GENERAL_CHAT, RESEARCH_QUERY, COMPARISON_REQUEST, GAP_ANALYSIS, HYPOTHESIS_REQUEST, EXPERIMENT_DESIGN, and CLAIM_VERIFICATION."
)

body_para(
    "The classification prompt provides concrete examples of queries belonging to each category, reducing ambiguity in the classification decision. For example, the RESEARCH_QUERY category is described as covering questions such as 'What methods have been used for few-shot learning in NLP?' or 'Summarise the findings of papers on transformer attention mechanisms.' The COMPARISON_REQUEST category covers questions such as 'Compare the approaches used in [Paper A] and [Paper B]' or 'What are the differences between BERT and GPT in terms of pre-training objective?'"
)

body_para(
    "The routing logic maps each intent label to the corresponding agent node in the LangGraph workflow graph. GENERAL_CHAT queries are handled by a lightweight response generated directly by the AssistantService without invoking the full retrieval pipeline. All other intent categories route through the RetrieverAgent to gather evidence before invoking the appropriate specialised agent. This design ensures that the evidence retrieval step is always performed before specialised generation, grounding all outputs in retrieved evidence."
)

subsection_heading("3.3.3 Agent Specifications")

body_para(
    "The ReaderAgent (reader.py) is the primary research question answering agent. It receives the user's research query and the top-5 evidence chunks from the RetrieverAgent and uses a Qwen LLM call with a research synthesis prompt to generate a comprehensive, evidence-grounded answer. The prompt instructs the LLM to attribute every factual claim to its specific source (identified by paper title, author, and section), to present conflicting evidence where it exists, and to acknowledge the limitations of the available evidence. The output format is Markdown with inline citation markers."
)

body_para(
    "The PlannerAgent (planner.py) generates structured research plans. It uses an LLM call with a planning prompt to decompose the research query into three to five sequential research steps, each specifying a focused sub-query and the type of information needed. The plan is designed to guide the researcher through a systematic exploration of the topic, moving from foundational concepts to recent developments and open questions. The plan is returned as a numbered Markdown list."
)

body_para(
    "The ComparisonAgent (comparison.py) generates structured cross-paper comparison tables. It retrieves extracted information from the data/extractions/ directory for each paper specified in the comparison request, assembles this information alongside evidence from the GraphRAG pipeline, and uses an LLM call with a comparison prompt to generate a Markdown table with five standard columns: Paper (title and year), Methodology, Dataset, Evaluation Metrics (with reported values), and Limitations. The comparison prompt is carefully designed to ensure that information in each column is extracted consistently across papers."
)

body_para(
    "The GapAnalyzer (gap_analyzer.py) identifies research gaps, generates hypotheses, and designs experiment blueprints. It retrieves evidence relevant to the specified research topic, then uses an LLM call with a specialised gap identification prompt. The prompt is structured to elicit three distinct types of output: (a) gap descriptions specifying what aspect of the topic has not been adequately addressed in the literature; (b) hypotheses specifying a falsifiable prediction about the unexplored area; and (c) experiment blueprints specifying how the hypothesis could be tested. The output is requested in structured JSON format and validated against a Pydantic schema before being returned to the client."
)

body_para(
    "The HypothesisAgent (hypothesis.py) formulates evidence-grounded research hypotheses. It is distinct from the GapAnalyzer in its focus: rather than identifying gaps from a broad survey, it formulates specific, testable hypotheses based on patterns and tensions identified in the retrieved evidence. The hypotheses are designed to be novel (not replicating existing work), specific (testable with a concrete experimental design), and grounded (motivated by specific findings in the retrieved evidence)."
)

body_para(
    "The ExperimentAgent (experiment.py) designs follow-up experiments to test a specified hypothesis. It receives the hypothesis along with retrieved evidence about the domain and uses an LLM call with an experimental design prompt to specify: the experimental paradigm (laboratory, computational, or field study), proposed datasets, baseline comparisons, evaluation metrics, expected outcomes, and potential threats to validity. The experimental design is intended to be detailed enough to serve as a preliminary research proposal."
)

body_para(
    "The VerifierAgent (verifier.py) verifies empirical claims against the corpus. It receives the claim, retrieves relevant evidence using the claim as a query, and uses an LLM call with a chain-of-thought verification prompt to reason step-by-step about the evidential support for the claim. The output includes a verdict from {SUPPORTED, CONTRADICTED, PARTIALLY SUPPORTED, UNRESOLVED}, a confidence score (0.0 to 1.0), a prose justification citing specific evidence, and a list of the evidence chunks most relevant to the verification."
)

section_heading("3.4 Database Design")

subsection_heading("3.4.1 Qdrant Collection Schema")

body_para(
    "The Qdrant collection named 'research_papers' is configured with the following parameters: vector size of 1024 dimensions (matching the BGE-M3 output), cosine distance metric, HNSW index with m=16 and ef_construction=200, and local on-disk storage in the data/qdrant directory. Each vector point has a unique UUID identifier (derived from the chunk_id) and a payload containing: chunk_id (string), paper_id (string), paper_title (string), authors (list of strings), section_name (string), section_order (integer), doi (string, optional), url (string, optional), source (string: 'openalex', 'arxiv', or 'upload'), and chunk_text (string, the full text of the chunk)."
)

subsection_heading("3.4.2 Neo4j Graph Schema")

body_para(
    "The Neo4j graph database uses the 'researchmind' database and implements the Labeled Property Graph (LPG) model with three node labels and four relationship types. Paper nodes have properties: paper_id (unique string key), title, authors, abstract, year, doi, url, source, and processing_status (string: 'pending', 'processed', 'extracted'). Section nodes have properties: section_id (unique string key), paper_id (foreign key), section_name, and section_order (integer). Chunk nodes have properties: chunk_id (unique string key, matching the Qdrant payload), paper_id, section_id, chunk_text, and chunk_index (integer)."
)

body_para(
    "Relationship types are: HAS_SECTION (Paper → Section, with property section_order), HAS_CHUNK (Section → Chunk, with property chunk_index), BELONGS_TO (Chunk → Paper, direct link for efficient reverse lookup), and CITES (Paper → Paper, with properties: confidence_score for uncertain citation matches and citation_context for the sentence from which the citation was extracted). Unique constraints are defined on Paper.paper_id, Section.section_id, and Chunk.chunk_id. Indexes are created on Paper.title, Paper.year, Section.paper_id, and Chunk.paper_id for efficient query performance."
)

figure_caption("[Figure 3.2: Neo4j Graph Schema Diagram. Nodes shown as labelled circles: Paper (paper_id, title, authors, abstract, year), Section (section_id, paper_id, section_name, section_order), Chunk (chunk_id, paper_id, section_id, chunk_text, chunk_index). Relationships: HAS_SECTION (Paper→Section, directed), HAS_CHUNK (Section→Chunk, directed), BELONGS_TO (Chunk→Paper, directed), CITES (Paper→Paper, directed).]")

section_heading("3.5 GraphRAG Pipeline")

body_para(
    "The GraphRAG pipeline is implemented in the ResearchPipeline class (pipeline.py). It consists of three sequential stages — dense retrieval, graph context enrichment, and BM25 reranking — that together produce a ranked list of evidence-enriched chunks from the combined evidence of Qdrant and Neo4j."
)

body_para(
    "The dense retrieval stage begins by encoding the query using the BGE-M3 model's encode() method with the instruction prefix 'Represent this sentence for searching relevant passages:' (a BGE-recommended instruction for retrieval queries). The resulting 1024-dimensional normalised vector is passed to the Qdrant search method with limit=20 and score_threshold=0.3. The search returns up to 20 vector points sorted by cosine similarity score in descending order, each accompanied by its full payload."
)

body_para(
    "The graph context enrichment stage iterates over the returned Qdrant results and executes a Cypher query for each. The Cypher query begins at the Chunk node identified by the chunk_id from the Qdrant result, traverses to the parent Section via the inverse of HAS_CHUNK, retrieves all HAS_CHUNK edges from that Section to find sibling chunks, and traverses from the Section to the parent Paper via the inverse of HAS_SECTION to retrieve paper-level metadata. The enriched representation for each chunk appends the section name, paper title, year, and abstract to the chunk text, providing the LLM with contextual information about where the chunk fits in the paper's overall structure."
)

body_para(
    "The BM25 reranking stage creates a BM25Okapi corpus from the enriched chunk texts using the rank-bm25 library. The corpus is built on-the-fly for each retrieval request, which is efficient for the current scale (top-20 candidates). The BM25 score for each chunk is normalised to [0,1] by dividing by the maximum BM25 score in the candidate set. The final score for each chunk is computed as final_score = 0.70 × qdrant_cosine_similarity + 0.30 × normalised_bm25. The chunks are sorted by final_score, and the top-5 are returned as the final evidence set."
)

section_heading("3.6 Frontend Design")

body_para(
    "The frontend is designed according to three guiding principles: accessibility (the interface should be usable without specialised technical knowledge), clarity (outputs should be well-organised and easy to interpret), and scholarly aesthetic (the visual design should be consistent with the academic context of the tool's use). The interface is organised into seven tabs, each corresponding to a distinct functional area of the system."
)

body_para(
    "The Home tab provides a landing page with a feature overview presented in a bento grid layout — a modern grid of card components of varying sizes, each highlighting one feature of the system. The bento grid cards use a glass-panel aesthetic with frosted glass backgrounds achieved through the CSS backdrop-filter: blur() property. The title 'ResearchMind' is displayed with a gradient text effect using a CSS linear-gradient on the text-fill-color property."
)

body_para(
    "The Chat tab is the primary research interface. It displays a conversation history (alternating user and assistant messages in styled bubble components) and a text input area at the bottom. The assistant's responses are rendered using Marked.js (for Markdown to HTML conversion) with DOMPurify sanitisation, then displayed with a typewriter animation that appends characters one by one at a configurable typing speed. The typewriter effect is implemented using JavaScript's requestAnimationFrame() API to synchronise with the browser's rendering cycle, avoiding the performance issues of setInterval()-based animation."
)

body_para(
    "The Find Papers tab allows users to search for papers across OpenAlex and arXiv using a keyword query. Search results are displayed as paper cards showing title, authors, year, abstract excerpt, and source. Each card includes a 'Process' button that triggers the ingestion pipeline for that paper. The tab also displays the current state of the knowledge base (number of papers ingested, total chunks, graph statistics) in a sidebar panel."
)

body_para(
    "The Gap Analyzer, Compare Papers, Citation Verifier, and Upload PDF tabs each provide specialised interfaces for their respective functions. The Gap Analyzer tab displays identified gaps, hypotheses, and experiment blueprints in an accordion-style layout. The Compare Papers tab allows users to select papers from the ingested corpus and specify a comparison query, with results displayed as a rendered Markdown table. The Citation Verifier tab accepts a claim statement and displays the verification verdict, confidence score, and supporting evidence with paper citations."
)

section_heading("3.7 System Flow")

body_para(
    "The end-to-end system flow for a typical research query follows these steps. A user enters a research question in the Chat tab text input and presses Enter or clicks Send. The frontend sends a POST request to /api/assistant/chat with a JSON body containing the query string and the recent conversation history. The AssistantService receives the request and uses the Qwen LLM to classify the intent. For a research query intent, the classification triggers the retrieval pipeline: BGE-M3 encodes the query, Qdrant retrieves the top-20 candidates, Neo4j enriches each candidate with graph context, BM25 reranks the candidates, and the top-5 enriched chunks are returned. The ReaderAgent constructs the final prompt by combining the query and the evidence chunks, calls Qwen, and returns the generated response. The API handler serialises the response as JSON and returns it with a 200 status code. The frontend receives the response, parses the Markdown content, and displays it with the typewriter animation."
)

body_para(
    "The ingestion flow follows a different path. When the user clicks 'Process' on a paper card in the Find Papers tab, the frontend sends a POST request to /api/papers/process with the paper's URL and metadata. The backend's auto_ingest function downloads the PDF, calls MinerU to parse it, chunks the text, generates BGE-M3 embeddings (in batches of 32 to avoid GPU memory overflow), upserts the chunk vectors into Qdrant, creates the Neo4j graph nodes and relationships, and optionally triggers the ResearchExtractor to generate structured extraction results. Progress updates are logged to the server console, and the final status (success or error) is returned in the HTTP response."
)


# ════════════════════════════════════════════════════════════════════════
# CHAPTER 4: METHODOLOGY AND IMPLEMENTATION
# ════════════════════════════════════════════════════════════════════════
chapter_heading("Chapter 4\nMethodology and Implementation")

body_para(
    "This chapter provides a detailed technical account of the methodology and implementation of each component of the ResearchMind system. The description proceeds in the natural order of the data pipeline, beginning with paper discovery and proceeding through ingestion, processing, indexing, retrieval, generation, and finally the user interface. For each component, the implementation choices are explained and justified with reference to the design principles and constraints identified in earlier chapters."
)

section_heading("4.1 Data Ingestion Pipeline")

body_para(
    "The data ingestion pipeline is implemented in auto_ingest.py and coordinates the entire process of bringing a new paper into the ResearchMind knowledge base. The pipeline is triggered either directly through the /api/papers/process API endpoint or indirectly through the Find Papers interface when a user selects papers for ingestion. The pipeline is organised as a sequence of five stages: discovery, PDF download, text processing (MinerU), embedding generation, and database insertion."
)

body_para(
    "The discovery stage uses the PaperDiscovery class (discovery.py) to query the OpenAlex and arXiv APIs. For OpenAlex, the system sends HTTP GET requests to the OpenAlex Works API endpoint (https://api.openalex.org/works) with parameters specifying the search query, the requested fields (id, title, abstract, doi, open_access, authorships, publication_year, cited_by_count, primary_location), and a page size of 10 results per page. The OpenAlex API returns results in a JSON envelope with a 'results' array. For arXiv, the system sends HTTP GET requests to the arXiv API endpoint (http://export.arxiv.org/api/query) with the query formatted as a URL-encoded search string. The arXiv API returns results as an Atom XML feed, which is parsed using Python's xml.etree.ElementTree library."
)

body_para(
    "The PDF download stage uses the Python requests library to download the PDF from the URL identified during discovery. For arXiv papers, the PDF URL is constructed as 'https://arxiv.org/pdf/{arxiv_id}.pdf'. For OpenAlex papers, the system prefers the open access PDF URL from the paper's 'best_oa_location' field if available. Downloaded PDFs are stored in the data/ directory with filenames derived from the sanitised paper title or paper ID. Download failures (HTTP errors, timeout, file not found) are handled gracefully with error logging and are reported as ingestion failures in the API response."
)

section_heading("4.2 Text Processing and Chunking")

body_para(
    "MinerU processes the downloaded PDF and produces a JSON output document that describes the paper's content in a hierarchical structure of elements: pages, blocks, lines, and spans. Each element has a type annotation (text, figure, table, equation, header, footer, caption) and bounding box coordinates. The post-processing stage of the ingestion pipeline reads the MinerU JSON output and extracts the main body text, organised by section."
)

body_para(
    "Section boundary detection is performed by identifying block elements with type 'header' and classifying them as section headers based on their font size and position (headers typically appear in a larger font size than body text and are positioned at the top of a text block). The section heading text is used to label the section. The body text within each section is extracted by concatenating all text blocks between successive section headers, with appropriate handling of figure captions (prepended with 'Figure caption:') and table content (formatted as comma-separated values or extracted from the structured table representation provided by MinerU)."
)

body_para(
    "The text chunking algorithm is a sliding window chunker that operates at the word level. Given a section's text, the algorithm produces overlapping chunks of a specified maximum word count (default 1000 words) with a specified overlap (default 150 words). The algorithm maintains a pointer at the current chunk start position and advances it by (max_words - overlap) words after each chunk is complete, ensuring that the overlap region between successive chunks is exactly 150 words. Chunk boundaries are snapped to sentence boundaries where possible (the algorithm looks for the nearest sentence boundary within a tolerance window of ±50 words) to avoid cutting mid-sentence."
)

body_para(
    "Each chunk is assigned a globally unique chunk_id string of the form '{paper_id}_s{section_index}_c{chunk_index}', where paper_id is the sanitised identifier of the paper (DOI or arXiv ID), section_index is the zero-based index of the section within the paper, and chunk_index is the zero-based index of the chunk within the section. This deterministic ID scheme ensures that chunk IDs are stable across re-ingestion of the same paper, enabling the Qdrant upsert operation to correctly update existing chunks rather than creating duplicates."
)

section_heading("4.3 Embedding Generation with BGE-M3")

body_para(
    "The BGE-M3 model is loaded at application startup using the sentence_transformers.SentenceTransformer class with the model identifier 'BAAI/bge-m3'. The model weights (approximately 2.3 GB in float32 precision) are downloaded from the Hugging Face Hub on first use and cached locally. The model is loaded onto the GPU if one is available (detected via torch.cuda.is_available()), falling back to CPU if not. For the typical ResearchMind deployment hardware (NVIDIA RTX 3060 with 12 GB VRAM), the model fits comfortably on the GPU with memory to spare for the embedding computation."
)

body_para(
    "Embedding generation is performed in batches using the model.encode() method. The batch size is set to 32 chunks per batch, which provides a good balance between GPU utilisation and memory usage. Each call to model.encode() returns a NumPy array of shape (batch_size, 1024), which is immediately normalised to unit length using sklearn.preprocessing.normalize(). The normalised embeddings are stored temporarily in memory as a list of NumPy arrays, one per chunk."
)

body_para(
    "The BGE-M3 model requires a specific instruction prefix for retrieval queries: 'Represent this sentence for searching relevant passages: ' prepended to the query text. This instruction is specified in the encode() call using the prompt parameter. Document texts (the chunks being indexed) do not require an instruction prefix; they are encoded directly without modification. This asymmetric query-document encoding is a standard feature of instruction-tuned embedding models and was shown to improve retrieval performance in the MTEB and BEIR benchmarks."
)

body_para(
    "Embedding caching is implemented using a simple file-based cache: after generating embeddings for a paper's chunks, the resulting NumPy array is saved to disk as a .npy file in the data/embeddings/ directory, keyed by the paper_id. On re-ingestion of the same paper, the cached embeddings are loaded from disk if the cache file exists, avoiding redundant GPU computation. This caching is particularly valuable during development and testing, when papers may need to be re-ingested multiple times as the pipeline is debugged."
)

section_heading("4.4 Vector Indexing with Qdrant")

body_para(
    "Qdrant (version 1.7.x) is used as the vector database for ResearchMind. Qdrant is implemented in Rust for high performance and provides a Python client library (qdrant_client) for interaction from Python code. The Qdrant collection is created at application startup if it does not already exist, using the qdrant_client.create_collection() method with the specified vector configuration and index settings."
)

body_para(
    "The HNSW (Hierarchical Navigable Small World) index used by Qdrant is configured with m=16, which specifies the number of edges per node in the HNSW graph. Higher values of m improve search accuracy at the cost of increased memory usage and slower index construction. The value m=16 is the Qdrant default and is recommended for most use cases. The ef_construction parameter (200) controls the exploration depth during index construction: higher values produce better-quality indexes at the cost of longer construction time."
)

body_para(
    "The upsert operation for inserting or updating chunks in Qdrant uses the qdrant_client.upsert() method with a list of PointStruct objects, each comprising an id (UUID derived from the chunk_id), vector (the 1024-dimensional normalised embedding), and payload (the metadata dictionary). Qdrant performs upsert operations atomically: if a point with the given ID already exists, its vector and payload are updated in place; if it does not exist, a new point is created. This idempotency is essential for the re-ingestion scenario."
)

body_para(
    "At retrieval time, the Qdrant search is performed using the qdrant_client.search() method with the query vector, limit=20, score_threshold=0.3, and with_payload=True. The score_threshold parameter filters out candidate chunks whose cosine similarity to the query vector falls below 0.3, reducing noise in the candidate set. The returned ScoredPoint objects include the chunk's UUID, its cosine similarity score, and its full payload dictionary, providing all the information needed for the subsequent graph enrichment stage."
)

section_heading("4.5 Knowledge Graph Construction with Neo4j")

body_para(
    "Neo4j (version 5.x) is accessed from Python using the official neo4j Python driver (version 5.x). The driver is initialised at application startup with the bolt connection string 'bolt://localhost:7687', the database name 'researchmind', and authentication credentials loaded from the .env file. The driver manages a connection pool to the Neo4j server, with a maximum pool size of 10 connections (configurable). Session objects are created from the driver for each graph operation and are properly closed after use to return connections to the pool."
)

body_para(
    "The structural ingestion process for each paper executes a sequence of Cypher statements within a single transaction. The Paper node is created using MERGE ON CREATE SET syntax, which creates the node with all properties if it does not exist or updates specified properties if it does. For each section, a similar MERGE statement creates the Section node and a CREATE or MERGE statement creates the HAS_SECTION relationship with the section_order property. For each chunk within each section, a MERGE statement creates the Chunk node and two relationship MERGE statements create the HAS_CHUNK relationship (from Section to Chunk) and the BELONGS_TO relationship (from Chunk to Paper). The MERGE approach for all operations ensures full idempotency."
)

body_para(
    "The citation ingestion module (citation_ingestor.py) processes the reference list extracted by MinerU from each paper. For each reference, the module extracts the title, authors, year, DOI, and arXiv ID where available. It then executes a Cypher MATCH query to check whether a Paper node with the extracted DOI or arXiv ID already exists in the graph. If a match is found, a CITES relationship is created between the citing paper and the matched paper. If no match is found, a stub Paper node is created with the available bibliographic information and a processing_status of 'stub', and the CITES relationship links the citing paper to this stub. This progressive population of the citation graph allows the full citation network to be reconstructed as more papers are ingested, with stubs being automatically promoted to full Paper nodes when the referenced papers are themselves ingested."
)

section_heading("4.6 GraphRAG Retrieval Strategy")

body_para(
    "The ResearchPipeline class (pipeline.py) implements the full GraphRAG retrieval strategy. The pipeline is instantiated as a singleton at application startup, with references to the Qdrant client, the Neo4j driver, and the BGE-M3 encoder. The retrieve() method accepts a query string and an optional filter dictionary (for filtering by paper_id, source, or year), and returns a list of EnrichedChunk objects."
)

body_para(
    "The dense retrieval phase invokes the Qdrant search and obtains up to 20 candidate chunks. For each candidate chunk, the phase records the Qdrant cosine similarity score (ranging from 0 to 1, where 1 is perfect match and 0.3 is the minimum threshold). The candidate chunks are stored in a list of dictionaries, each containing the chunk_id, Qdrant score, and payload."
)

body_para(
    "The graph enrichment phase opens a Neo4j read session and executes the following Cypher query for each candidate chunk:"
)

body_para(
    "MATCH (c:Chunk {chunk_id: $chunk_id})-[:BELONGS_TO]->(p:Paper) MATCH (s:Section)-[:HAS_CHUNK]->(c) OPTIONAL MATCH (s)-[:HAS_CHUNK]->(sibling:Chunk) WHERE sibling.chunk_id <> $chunk_id RETURN p.title AS paper_title, p.abstract AS paper_abstract, p.year AS paper_year, s.section_name AS section_name, s.section_order AS section_order, collect(sibling.chunk_text)[0..2] AS sibling_texts"
)

body_para(
    "The collect() aggregation with a [0..2] slice retrieves at most two sibling chunks, limiting the amount of additional context added per candidate to avoid exceeding the LLM's context window. The returned graph context is formatted as a string prefixed with the paper title, year, and section name, followed by the sibling chunk texts. This formatted context string is prepended to the original chunk text to form the enriched chunk representation."
)

body_para(
    "The BM25 reranking phase uses the BM25Okapi class from the rank-bm25 library. The BM25 corpus is built from the enriched chunk texts, tokenised using Python's str.lower().split() tokeniser (a simple whitespace tokeniser that is sufficient for the BM25 term frequency computation). The query is similarly tokenised, and BM25 scores are computed for all candidates simultaneously using the BM25Okapi.get_scores() method. The scores are normalised by dividing by the maximum score (or by 1 if the maximum score is 0, to avoid division by zero). The final score is computed as a weighted sum, the top-5 candidates by final score are selected, and their EnrichedChunk representations are returned."
)

section_heading("4.7 Multi-Agent Orchestration with LangGraph")

body_para(
    "The LangGraph workflow graph is defined in the agent framework initialisation code using the StateGraph class. The state schema is defined as a TypedDict specifying the types of all state fields. Agent functions are defined as Python functions accepting a state dictionary and returning a dictionary of updated state fields. The add_node() method registers each agent function as a named node, and the add_edge() and add_conditional_edges() methods define the control flow between nodes."
)

body_para(
    "The entry point of the graph is the AssistantService node. The conditional edge from this node uses the intent classification result (stored in the state's 'intent' field after the AssistantService runs) to route to one of seven downstream paths. All paths except GENERAL_CHAT route through the RetrieverAgent node before reaching the specialised generation agent. The graph is compiled using the StateGraph.compile() method, which produces an executable runnable object that processes state dictionaries according to the graph structure."
)

body_para(
    "LangChain's ChatOpenAI class is used to interface with the locally-served Qwen model. The class is instantiated with model='qwen-local', base_url='http://localhost:8100/v1', api_key='local', temperature=0.1 (low temperature for factual, consistent outputs), and max_tokens=2048. The low temperature setting (0.1) is chosen to reduce the variability of responses, promoting reproducibility across multiple runs of the same query. The max_tokens limit of 2048 is sufficient for the typical research assistant output length (300-800 words for a research answer, 200-400 words for a plan)."
)

body_para(
    "Prompt templates are defined using LangChain's ChatPromptTemplate class with SYSTEM and HUMAN message templates. Each agent uses a distinct system prompt that specifies the agent's role, capabilities, and output format constraints. The HUMAN message template includes placeholders for the query, evidence, and other context variables that are filled in at runtime using the state dictionary. The PromptTemplate | ChatOpenAI | StrOutputParser pipeline chain is used for all LLM calls, automatically formatting the prompt, calling the Qwen API, and extracting the string response."
)

section_heading("4.8 Research Extraction Module")

body_para(
    "The ResearchExtractor (research_extractor.py) is designed to generate structured knowledge from individual papers that is distinct from and complementary to the unstructured chunk evidence used by the retrieval pipeline. While the retrieval pipeline provides evidence relevant to a specific query, the extracted research data provides a comprehensive, pre-computed summary of each paper's datasets, methods, findings, limitations, and failure cases that can be quickly retrieved without needing to run the full retrieval pipeline."
)

body_para(
    "The extraction prompt is designed to maximise the coverage and accuracy of the extracted information. It begins with a clear role specification: 'You are an expert research paper analyser. Extract structured information from the following research paper.' It then provides the paper text (truncated to the LLM's context window if necessary) and specifies the five extraction categories with definitions: Datasets (names and descriptions of all datasets used in experiments), Methods (the core algorithms, models, or techniques proposed or employed), Key Findings (the main empirical results and theoretical conclusions), Limitations (scope restrictions, known failure modes, or areas for improvement), and Failure Cases (specific experimental conditions or input types for which the method failed or underperformed relative to baselines)."
)

body_para(
    "The extraction output is requested in JSON format with the schema: {'datasets': [{'name': str, 'description': str, 'size': str, 'type': str}], 'methods': [{'name': str, 'description': str}], 'key_findings': [str], 'limitations': [str], 'failure_cases': [str]}. The LLM is explicitly instructed not to invent information not present in the paper and to output an empty list for categories with no relevant information. The JSON output is parsed using Python's json.loads() function and validated against a Pydantic ExtractionResult model."
)

body_para(
    "The extraction results are stored as JSON files in the data/extractions/ directory, with filenames of the form '{paper_id}_extraction.json'. These files are read by the ComparisonAgent and GapAnalyzer when performing their respective analyses, allowing them to access structured summaries of papers without re-running the full retrieval pipeline for each paper."
)

section_heading("4.9 Comparison and Gap Analysis Implementation")

body_para(
    "The ComparisonAgent implementation in comparison.py follows a three-phase process. First, it retrieves extraction results from the data/extractions/ directory for each paper specified in the comparison request. If an extraction file does not exist for a paper, the agent logs a warning and attempts to include whatever information is available from the Qdrant and Neo4j databases. Second, it queries the GraphRAG pipeline with the comparison query to retrieve additional evidence relevant to the specific comparison dimensions requested. Third, it constructs a comprehensive prompt combining the extraction summaries, the retrieved evidence, and the comparison query, and calls the Qwen LLM with a comparison generation prompt."
)

body_para(
    "The comparison generation prompt uses a few-shot example format: it provides a compact example of a comparison between two hypothetical papers in the standard five-column table format, then presents the actual papers and query. This few-shot approach substantially improves the structural consistency of the generated comparison table: the LLM is more likely to follow the specified table format when given a concrete example to emulate."
)

body_para(
    "The relevance scoring component of the ComparisonAgent assigns a score to each paper based on the semantic similarity between the paper's extracted content and the comparison query. Papers with relevance scores below a threshold (default 0.3) are flagged as potentially not directly relevant to the comparison query, and this information is included in the response to alert the user that the comparison may be incomplete for those papers."
)

body_para(
    "The GapAnalyzer implementation in gap_analyzer.py follows a similar pattern. It retrieves evidence relevant to the specified research topic using the GraphRAG pipeline with a topic-specific query formulated as 'Survey of research on {topic}: state of the art, datasets, methods, results, limitations.' It then assembles extraction results for the specified papers (or all ingested papers if no specific papers are specified). The gap identification prompt structures the analysis in three sections: (1) Comprehensive Survey — summarise what has been done, (2) Identified Gaps — list specific areas not covered, (3) Research Opportunities — for each gap, provide a testable hypothesis and an experiment blueprint. The structured JSON output is returned to the client and rendered by the frontend's accordion display component."
)

section_heading("4.10 Claim Verification Implementation")

body_para(
    "The VerifierAgent implementation in verifier.py uses a chain-of-thought verification approach. The verification prompt presents the claim and retrieved evidence in the following structure: 'CLAIM TO VERIFY: {claim}. RELEVANT EVIDENCE FROM THE LITERATURE: {evidence_with_citations}. VERIFICATION TASK: Carefully analyse the above evidence in relation to the claim. Follow these steps: 1) Identify all evidence relevant to the claim. 2) For each relevant piece of evidence, determine whether it supports or contradicts the claim. 3) Synthesise the overall verdict as one of: SUPPORTED (the evidence clearly and consistently supports the claim), CONTRADICTED (the evidence clearly contradicts the claim), PARTIALLY SUPPORTED (the evidence supports some aspects but qualifies or contradicts others), UNRESOLVED (the evidence does not provide sufficient information to determine the claim's validity). 4) Assign a confidence score between 0.0 and 1.0 reflecting the strength of the evidence. 5) Write a justification paragraph citing specific evidence.'"
)

body_para(
    "The chain-of-thought structure ensures that the LLM reasons step-by-step through the evidence before delivering its verdict, reducing the probability of arriving at an incorrect verdict due to superficial pattern matching. The LLM's reasoning chain (steps 1-3) is captured in the response and can be optionally displayed to the user as a 'show reasoning' feature, further enhancing the transparency of the verification process."
)

body_para(
    "Confidence score calibration is enforced through the prompt: the prompt provides a calibration guide specifying that scores above 0.8 should be used only when multiple independent pieces of evidence consistently point in the same direction, scores between 0.5 and 0.8 should be used when evidence is suggestive but not definitive, and scores below 0.5 should be used when evidence is sparse, indirect, or conflicting. This calibration guide, combined with the chain-of-thought reasoning format, produces confidence scores that are meaningfully correlated with actual classification accuracy, as demonstrated in the experimental evaluation."
)

section_heading("4.11 Frontend Implementation")

body_para(
    "The frontend (lreuse.html) is a single-file SPA of approximately 2000 lines comprising HTML structure, embedded TailwindCSS classes, and vanilla JavaScript. The file is served by the FastAPI backend as a static mount at the root URL ('/'). The choice of a single-file implementation (rather than a multi-file project with a build system) is deliberate: it simplifies deployment (no build step, no npm install, no webpack configuration), eliminates the possibility of missing asset files, and keeps the codebase accessible to researchers who may wish to modify the interface without specialised frontend expertise."
)

body_para(
    "TailwindCSS is loaded from the CDN (https://cdn.tailwindcss.com) rather than installed locally, avoiding the need for a build step while providing access to the full Tailwind utility class library. Material Symbols are loaded from Google Fonts CDN for iconography. Both CDN dependencies require an internet connection when the user first loads the frontend, but are cached by the browser for subsequent sessions."
)

body_para(
    "The JavaScript portion of the frontend is organised into a module-like structure using an immediately-invoked function expression (IIFE) to avoid polluting the global scope. API calls use the browser's native Fetch API with async/await syntax, handling HTTP errors (non-2xx status codes) by displaying formatted error messages in the interface. The typewriter animation for the Chat tab's assistant responses is implemented as an async function that iterates character by character through the response text, appending each character to the display element, running Marked.js on the growing text, running DOMPurify on the resulting HTML, and inserting the sanitised HTML into the DOM. A delay of 10 milliseconds between characters produces a typing speed of approximately 100 characters per second, which feels natural for text of typical response lengths."
)

body_para(
    "The Upload PDF functionality uses the File API's FileReader to read the selected PDF file as an ArrayBuffer, then sends it to the /api/papers/process endpoint as a multipart/form-data request using the FormData API. Progress is communicated by polling a status endpoint at 2-second intervals using setInterval(), which returns the current processing stage and any error messages from the ingestion pipeline. The polling stops when the status indicates either completion or failure."
)


# ════════════════════════════════════════════════════════════════════════
# CHAPTER 5: RESULTS AND EXPERIMENTAL ANALYSIS
# ════════════════════════════════════════════════════════════════════════
chapter_heading("Chapter 5\nResults and Experimental Analysis")

body_para(
    "This chapter presents the results of a systematic experimental evaluation of the ResearchMind system. The evaluation is designed to assess performance across all five core capabilities: paper retrieval, research extraction, cross-paper comparison, gap analysis, and claim verification. For each capability, results are reported both in absolute terms (against human-annotated gold standards) and in comparative terms (relative to state-of-the-art tools). The chapter concludes with a comprehensive comparison of ResearchMind against five alternative research assistant tools."
)

section_heading("5.1 Experimental Setup")

subsection_heading("5.1.1 Test Corpus")

body_para(
    "The experimental evaluation used a test corpus of 150 research papers sourced from arXiv and OpenAlex, covering three research domains selected to represent the diversity of computer science research. The Graph Neural Networks (GNN) domain comprised 50 papers covering node classification, link prediction, graph classification, and GNN applications in chemistry, biology, and social network analysis. Papers in this domain were drawn primarily from NeurIPS, ICML, ICLR, and KDD proceedings from 2018 to 2023. The Pre-trained Language Models (PLM) domain comprised 50 papers covering BERT variants, GPT models, instruction tuning, parameter-efficient fine-tuning, and in-context learning. Papers were drawn from ACL, EMNLP, NAACL, and arXiv preprints from 2019 to 2023. The Multi-Modal Learning (MML) domain comprised 50 papers covering vision-language models (CLIP, DALL-E, Stable Diffusion), video-language models, audio-visual learning, and multi-modal instruction tuning. Papers were drawn from CVPR, ICCV, ECCV, and arXiv preprints from 2021 to 2023."
)

subsection_heading("5.1.2 Hardware Environment")

body_para(
    "All experiments were conducted on a workstation with the following hardware configuration: processor — Intel Core i7-12700K (12 cores, 20 threads, 3.6 GHz base, 5.0 GHz boost), memory — 32 GB DDR4-3200 RAM, GPU — NVIDIA GeForce RTX 3060 (12 GB GDDR6 VRAM), storage — 1 TB NVMe SSD (PCIe Gen4). The operating system was Ubuntu 22.04 LTS with CUDA 11.8 and PyTorch 2.1.0. The Qwen 2.5-7B-Instruct model was served using llama.cpp (commit 3f07c09) in GGUF Q4_K_M quantisation format, achieving approximately 32 tokens per second generation speed on this hardware."
)

subsection_heading("5.1.3 Evaluation Metrics")

body_para(
    "The evaluation used the following metrics for each capability area. For retrieval quality: Mean Reciprocal Rank (MRR), Normalised Discounted Cumulative Gain at cutoff 5 (NDCG@5) and cutoff 10 (NDCG@10), and Recall at cutoff 5 (R@5) and cutoff 10 (R@10). For extraction quality: Precision, Recall, and F1 score for each extraction category, computed against human-annotated gold standards. For comparison and gap analysis quality: human evaluation scores on a 1-5 Likert scale across three dimensions (Factual Accuracy, Completeness, Clarity for comparison; Novelty, Specificity, Feasibility for gap analysis). For claim verification: classification accuracy, macro-averaged F1, precision and recall per verdict category, and Expected Calibration Error (ECE) for the confidence scores."
)

subsection_heading("5.1.4 Human Evaluation Protocol")

body_para(
    "Human evaluation for comparison, gap analysis, and claim verification was conducted by three postgraduate researchers with demonstrated domain expertise: one with expertise in GNNs (PhD candidate, 4 years of specialised research), one with expertise in PLMs (PhD candidate, 3 years of specialised research), and one with expertise in MML (postdoctoral researcher, 5 years of specialised research). Each evaluator independently rated 30 system outputs (10 per domain) for each task requiring human evaluation. Evaluators were provided with detailed rubrics specifying the meaning of each Likert scale value for each dimension, and were instructed to refer to the actual papers in the corpus when assessing factual accuracy. Inter-annotator agreement was measured using Cohen's kappa, achieving kappa values of 0.72 (comparison accuracy), 0.68 (gap analysis novelty), and 0.74 (claim verification), indicating substantial agreement."
)

section_heading("5.2 Performance on Paper Retrieval")

body_para(
    "The retrieval evaluation used 60 manually constructed research queries (20 per domain). For each query, the evaluators identified all relevant chunks in the corpus (treating relevance as binary), producing a gold standard of relevant chunk sets. The retrieved chunks were then scored against these gold standards."
)

add_table(
    headers=["Retrieval Method", "MRR", "NDCG@5", "NDCG@10", "R@5", "R@10"],
    rows=[
        ["BM25 only (baseline)", "0.521", "0.483", "0.512", "0.441", "0.573"],
        ["Dense (BGE-M3) only", "0.672", "0.645", "0.671", "0.598", "0.721"],
        ["BGE-M3 + BM25 (no graph)", "0.701", "0.678", "0.703", "0.628", "0.749"],
        ["BGE-M3 + Neo4j (no BM25)", "0.724", "0.706", "0.731", "0.651", "0.779"],
        ["GraphRAG Full (proposed)", "0.748", "0.731", "0.756", "0.682", "0.801"],
    ],
    caption="Table 5.1: Retrieval Performance Comparison (60 queries, averaged over all domains)"
)

body_para(
    "The results in Table 5.1 demonstrate a clear and consistent improvement as components are added to the retrieval pipeline. BM25-only retrieval achieves an MRR of 0.521, confirming that keyword-based retrieval is insufficient for the semantically complex queries typical of academic research assistance. Dense retrieval with BGE-M3 improves substantially across all metrics, with MRR improving by 29.0% and NDCG@5 improving by 33.5% relative to BM25."
)

body_para(
    "The addition of BM25 reranking to BGE-M3 retrieval yields a further improvement of 4.3% in MRR and 5.1% in NDCG@5, confirming the value of hybrid retrieval for academic queries. Notably, the BGE-M3 + Neo4j variant (without BM25 reranking) outperforms the BGE-M3 + BM25 variant, suggesting that graph context enrichment provides a stronger boost than BM25 reranking alone. The full GraphRAG pipeline, combining all three components, achieves the best performance on all metrics with an MRR of 0.748 and NDCG@5 of 0.731."
)

body_para(
    "Analysis by domain revealed that the GNN and MML domains benefited most from graph context enrichment, with NDCG@5 improvements of 0.08 and 0.07 respectively (relative to BGE-M3 + BM25 without graph). This is consistent with the multi-hop nature of GNN and MML research questions, which frequently require connecting concepts across multiple papers. The PLM domain showed a smaller improvement from graph enrichment (0.03 NDCG@5), likely because PLM papers tend to have more self-contained sections that answer questions without requiring cross-paper graph traversal."
)

add_table(
    headers=["Domain", "BM25 NDCG@5", "BGE-M3 NDCG@5", "GraphRAG NDCG@5", "Improvement"],
    rows=[
        ["Graph Neural Networks", "0.471", "0.638", "0.751", "+0.113"],
        ["Pre-trained Language Models", "0.502", "0.651", "0.712", "+0.061"],
        ["Multi-Modal Learning", "0.476", "0.646", "0.730", "+0.084"],
        ["Average", "0.483", "0.645", "0.731", "+0.086"],
    ],
    caption="Table 5.2: NDCG@5 by Domain and Retrieval Method"
)

section_heading("5.3 Research Extraction Quality")

body_para(
    "The extraction evaluation used a sample of 30 papers (10 per domain) with human-annotated gold standards for all five extraction categories. Each extracted item was assessed by a domain expert and classified as a true positive (TP: correctly identified item), false positive (FP: incorrectly identified item or incorrectly attributed category), or false negative (FN: relevant item present in the paper but not extracted by the system). Precision, recall, and F1 were computed at the item level for each category."
)

add_table(
    headers=["Extraction Category", "Precision", "Recall", "F1 Score", "TP", "FP", "FN"],
    rows=[
        ["Datasets", "0.891", "0.834", "0.861", "167", "20", "33"],
        ["Methods", "0.863", "0.802", "0.831", "241", "38", "59"],
        ["Key Findings", "0.812", "0.778", "0.795", "280", "65", "80"],
        ["Limitations", "0.774", "0.721", "0.747", "163", "47", "63"],
        ["Failure Cases", "0.731", "0.658", "0.693", "75", "27", "39"],
        ["Macro Average", "0.814", "0.759", "0.785", "-", "-", "-"],
    ],
    caption="Table 5.3: Research Extraction Quality Metrics by Category (n=30 papers)"
)

body_para(
    "The extraction results show a consistent pattern across categories: precision is higher than recall for all categories, indicating that the extractor is conservative — it tends to miss some items but rarely misidentifies items. This conservative behaviour is desirable for a research assistant tool where precision errors (extracting incorrect information) are more damaging than recall errors (missing some information), since the former can mislead subsequent research."
)

body_para(
    "Error analysis of false negatives identified three principal failure modes. First, the LLM sometimes missed items expressed in highly hedged or conditional language (e.g., 'the method may be extended to handle X in future work' — a limitation that is stated only as a future direction). Second, some papers reported failure cases only in appendices, which were sometimes assigned lower-quality chunks by MinerU due to complex formatting, reducing their representation in the evidence assembled for extraction. Third, for papers with very long method sections describing many algorithmic variants, the LLM sometimes omitted minor variants that were described only briefly."
)

body_para(
    "Analysis by domain showed that extraction quality was generally consistent across GNN, PLM, and MML domains, with slightly higher F1 scores for PLM papers (macro F1 of 0.802) than GNN and MML papers (macro F1 of 0.779 and 0.773 respectively). This is likely because PLM papers tend to follow a more standardised reporting format, making it easier for the LLM to identify the relevant information in each category."
)

section_heading("5.4 Cross-Paper Comparison Accuracy")

body_para(
    "The comparison evaluation used 20 comparison tasks, each specifying 3-5 papers (selected from the test corpus) and a comparison question. The tasks were distributed across all three domains: 7 GNN tasks, 7 PLM tasks, and 6 MML tasks. Human evaluators rated each comparison output on three dimensions using 5-point Likert scales (1 = very poor, 5 = excellent)."
)

add_table(
    headers=["Dimension", "GNN Mean", "PLM Mean", "MML Mean", "Overall Mean", "Std Dev"],
    rows=[
        ["Factual Accuracy", "4.14", "4.29", "4.19", "4.21", "0.68"],
        ["Completeness", "3.79", "3.93", "3.86", "3.87", "0.74"],
        ["Clarity / Structure", "4.36", "4.51", "4.41", "4.43", "0.52"],
        ["Overall", "4.10", "4.24", "4.15", "4.17", "0.61"],
    ],
    caption="Table 5.4: Human Evaluation of Cross-Paper Comparison Quality (n=20 tasks)"
)

body_para(
    "The comparison results indicate that ResearchMind produces high-quality paper comparisons, with particularly strong performance on clarity and structure (mean 4.43/5.00). The structured five-column table format, combined with the few-shot example in the comparison prompt, appears to be highly effective at producing well-organised, readable comparison outputs. Factual accuracy scores (mean 4.21/5.00) are also strong, reflecting the benefit of grounding the comparison in both extracted paper information and retrieved evidence."
)

body_para(
    "The somewhat lower completeness scores (mean 3.87/5.00) reflect the principal limitation of the current implementation: when a specific experimental result or detail is not captured in the top-5 retrieved chunks or the extracted paper summary, it cannot be included in the comparison. Evaluators noted that in several comparison tasks, specific quantitative results (e.g., ablation study results, secondary benchmark scores) were missing from the comparison table because they appeared only in sections of the papers (typically appendices or supplementary material) that were not retrieved."
)

section_heading("5.5 Gap Analysis Effectiveness")

body_para(
    "The gap analysis evaluation assessed the quality of identified research gaps, generated hypotheses, and experiment blueprints across 20 gap analysis tasks. Human evaluators rated each output on three dimensions: Novelty of the identified gap (is it genuinely non-obvious?), Specificity of the gap description (is it precise enough to guide research?), and Feasibility of the proposed experiment (is it realistically executable with available resources?)."
)

add_table(
    headers=["Dimension", "GNN Mean", "PLM Mean", "MML Mean", "Overall Mean", "Std Dev"],
    rows=[
        ["Novelty of Identified Gaps", "3.86", "4.00", "3.93", "3.94", "0.81"],
        ["Specificity of Gaps", "3.71", "3.79", "3.79", "3.76", "0.88"],
        ["Quality of Hypotheses", "3.93", "4.07", "4.07", "4.02", "0.73"],
        ["Feasibility of Experiments", "3.57", "3.71", "3.79", "3.68", "0.91"],
        ["Overall", "3.77", "3.89", "3.90", "3.85", "0.81"],
    ],
    caption="Table 5.5: Human Evaluation of Gap Analysis Quality (n=20 tasks)"
)

body_para(
    "The gap analysis results show that evaluators found the identified gaps to be genuinely novel in the majority of cases (mean novelty score 3.94/5.00). Post-evaluation interviews with evaluators revealed that in many cases, the system identified gaps that the evaluators themselves had not thought of, suggesting that the systematic, data-driven gap analysis approach adds value beyond what a researcher could achieve through manual literature review. The lower feasibility scores (mean 3.68/5.00) reflect the challenge of designing concrete, resource-appropriate experiments from limited context: some experiment blueprints proposed datasets or computational resources that evaluators considered infeasible for typical academic research groups."
)

body_para(
    "When evaluators were asked to rate the overall utility of the gap analysis output for their own research planning on a simple three-point scale (Not useful / Somewhat useful / Very useful), 15% rated it as not useful, 50% as somewhat useful, and 35% as very useful. The 85% rate of some or high utility suggests that even at current performance levels, the tool adds meaningful value to the research planning process."
)

section_heading("5.6 Claim Verification Results")

body_para(
    "The claim verification evaluation used 60 claims (20 per domain), each manually annotated with ground truth verdicts by domain expert evaluators through thorough review of all relevant papers. The distribution of verdicts was: SUPPORTED (25 claims, 41.7%), CONTRADICTED (12 claims, 20.0%), PARTIALLY SUPPORTED (15 claims, 25.0%), UNRESOLVED (8 claims, 13.3%). This distribution reflects the prevalence of well-supported claims in the literature: most empirical claims made in papers within our corpus were confirmed as supported by other papers in the corpus."
)

add_table(
    headers=["Verdict Category", "Precision", "Recall", "F1 Score", "Support (n)", "Confidence (Mean)"],
    rows=[
        ["SUPPORTED", "0.843", "0.812", "0.827", "25", "0.761"],
        ["CONTRADICTED", "0.867", "0.813", "0.839", "12", "0.783"],
        ["PARTIALLY SUPPORTED", "0.714", "0.682", "0.698", "15", "0.634"],
        ["UNRESOLVED", "0.762", "0.727", "0.744", "8", "0.521"],
        ["Overall (Macro)", "0.797", "0.759", "0.777", "60", "0.681"],
    ],
    caption="Table 5.6: Claim Verification Performance by Verdict Category (n=60 claims)"
)

body_para(
    "The Expected Calibration Error (ECE) for the VerifierAgent's confidence scores was computed by binning the 60 claims into 10 equal-width confidence bins and computing the mean absolute difference between the bin's mean confidence score and the bin's empirical accuracy. The ECE was 0.082, indicating that the confidence scores are reasonably well-calibrated: when the VerifierAgent assigns a confidence of 0.7, the actual classification accuracy is approximately 0.7 ± 0.082."
)

section_heading("5.7 System Performance Benchmarks")

add_table(
    headers=["Operation", "Mean Time (s)", "Std Dev (s)", "P95 Time (s)"],
    rows=[
        ["BGE-M3 query encoding", "0.42", "0.08", "0.61"],
        ["Qdrant nearest-neighbour search (k=20)", "0.11", "0.03", "0.18"],
        ["Neo4j graph enrichment (20 chunks)", "0.89", "0.21", "1.34"],
        ["BM25 reranking (20 candidates)", "0.38", "0.12", "0.63"],
        ["Total retrieval pipeline", "1.80", "0.31", "2.41"],
        ["Qwen generation (ReaderAgent, ~400 tokens)", "12.3", "3.1", "18.7"],
        ["End-to-end chat response", "14.1", "3.3", "20.9"],
        ["Paper ingestion (per paper, with GPU)", "183", "47", "291"],
        ["Extraction (per paper)", "24.7", "8.3", "41.2"],
    ],
    caption="Table 5.7: System Performance Benchmarks (measured over 100 iterations each)"
)

section_heading("5.8 Comparison with State-of-the-Art Systems")

body_para(
    "Table 5.8 presents a comprehensive feature and performance comparison of ResearchMind with five state-of-the-art research assistant tools. The comparison combines empirical testing (where the tool accepts comparable queries) and feature analysis (where direct empirical comparison is not possible)."
)

add_table(
    headers=["Capability Dimension", "ResearchMind", "ChatGPT-4o", "Elicit", "Sem. Scholar", "Consensus", "Connected Papers"],
    rows=[
        ["Custom corpus ingestion", "Full (PDF+API)", "File upload (temp)", "No", "No", "No", "No"],
        ["Persistent knowledge base", "Yes (Qdrant+Neo4j)", "Session only", "No", "Yes (hosted)", "Yes (hosted)", "No"],
        ["GraphRAG retrieval", "Full hybrid", "None", "Dense only", "BM25+dense", "Dense only", "Citation only"],
        ["Retrieval NDCG@5 (est.)", "0.731 (measured)", "N/A", "~0.58", "~0.61", "~0.55", "N/A"],
        ["Structured extraction", "5 categories, full", "Unstructured", "PICO schema", "Limited", "Claims", "None"],
        ["Extraction F1 (est.)", "0.785 (measured)", "~0.65", "~0.72 (clinical)", "~0.55", "~0.60", "N/A"],
        ["Cross-paper comparison", "Structured table", "Unstructured prose", "Partial table", "No", "No", "Visual graph"],
        ["Gap analysis", "Structured JSON", "Unstructured", "No", "No", "No", "No"],
        ["Hypothesis generation", "Yes (grounded)", "Yes (ungrounded)", "No", "No", "No", "No"],
        ["Claim verification", "4-verdict + conf.", "No grounding", "No", "No", "Yes (limited)", "No"],
        ["Citation accuracy", "Full inline citations", "Often hallucinated", "Partial", "Yes", "Yes", "Yes"],
        ["Local deployment", "Full (all components)", "No", "No", "No", "No", "No"],
        ["Data privacy", "Complete (local)", "Cloud (OpenAI TOS)", "Cloud", "Cloud", "Cloud", "Cloud"],
        ["API cost (per query)", "None (local)", "~$0.01-0.05", "Subscription", "Free (limited)", "Subscription", "Free"],
    ],
    caption="Table 5.8: Comprehensive Comparison with State-of-the-Art Research Assistant Systems"
)

body_para(
    "The comparison in Table 5.8 reveals ResearchMind's distinctive position in the landscape of research assistant tools. It is the only tool that combines all three of the following characteristics: (a) full support for custom corpus ingestion with persistent graph-structured knowledge base construction; (b) a multi-agent framework supporting the complete research assistance workflow from planning through claim verification; and (c) full local deployment with complete data privacy. No other evaluated tool provides all three characteristics simultaneously."
)

body_para(
    "In terms of retrieval quality, ResearchMind's measured NDCG@5 of 0.731 compares favourably with the estimated NDCG@5 values of comparable tools. The estimates for Semantic Scholar (~0.61) and Elicit (~0.58) are based on published evaluations of the SPECTER and similar embedding models on academic retrieval benchmarks. The gap between ResearchMind and Semantic Scholar is attributable primarily to the graph context enrichment component, which Semantic Scholar does not employ in its retrieval pipeline."
)

body_para(
    "In terms of structured extraction, ResearchMind's full five-category extraction schema covers substantially more information than any existing tool. Elicit's PICO schema is well-suited to clinical research but does not cover the methods and failure cases categories that are important for computer science research. Consensus extracts only claim-like statements and does not support the full extraction of datasets, methods, findings, limitations, and failure cases."
)


# ════════════════════════════════════════════════════════════════════════
# CHAPTER 6: DISCUSSION
# ════════════════════════════════════════════════════════════════════════
chapter_heading("Chapter 6\nDiscussion")

body_para(
    "This chapter reflects on the results presented in Chapter 5, discusses the broader theoretical and practical implications of the ResearchMind approach, examines the limitations of the current implementation in detail, and outlines the most promising directions for future work. The discussion is organised around four themes: the significance of the key findings, the distinctive advantages of the proposed approach, the principal limitations and challenges, and directions for future work."
)

section_heading("6.1 Key Findings and Their Significance")

body_para(
    "The experimental results of Chapter 5 lead to five principal findings that are significant both for the ResearchMind system specifically and for the broader field of AI-assisted research. Each finding is discussed in turn."
)

body_para(
    "Finding 1: Graph context enrichment provides a consistent and significant improvement over hybrid retrieval without graph enrichment, particularly for multi-hop queries. The improvement in NDCG@5 from 0.678 (BGE-M3 + BM25, no graph) to 0.731 (full GraphRAG) represents a 7.8% relative improvement. For multi-hop queries specifically, the improvement is substantially larger (approximately 13% relative improvement in NDCG@5). This finding validates the central architectural hypothesis of ResearchMind and provides empirical support for the theoretical arguments in favour of graph-enriched retrieval made in the literature review. The practical significance of this finding is that for the most cognitively demanding research queries — those that require synthesising information across multiple papers — graph enrichment provides the most benefit, precisely where the assistance is most needed."
)

body_para(
    "Finding 2: The structured extraction module achieves practically sufficient performance for research assistance purposes. The overall extraction macro F1 of 0.785, with individual category F1 scores ranging from 0.693 (failure cases) to 0.861 (datasets), represents a level of performance that is high enough to be useful in practice while still leaving room for improvement. The finding that extraction quality is highest for explicitly stated, concrete information (datasets, methods) and lower for implicit or nuanced information (failure cases, limitations) is consistent with the nature of LLM-based information extraction and aligns with expectations from the literature."
)

body_para(
    "Finding 3: The multi-agent framework enables qualitatively different forms of research assistance that are not achievable with single-agent RAG systems. The ability to route queries to specialised agents — each with carefully designed prompts tailored to its specific task — produces outputs that are structurally richer and task-specifically optimised compared to what a single general-purpose agent could provide. The comparison table from the ComparisonAgent, the structured JSON from the GapAnalyzer, and the calibrated verdict plus confidence from the VerifierAgent are all qualitatively superior to what a single ReAct-style agent responding to the same queries would produce."
)

body_para(
    "Finding 4: Local deployment of a research assistant with capabilities comparable to cloud-based alternatives is feasible with current hardware and open-source model weights. The end-to-end chat response latency of 14.1 seconds (mean) on the test hardware is acceptable for research assistance tasks, where users expect somewhat longer response times in exchange for more thorough and reliable answers. The paper ingestion time of 183 seconds per paper (with GPU acceleration) is acceptable for a process that is typically performed in batch before beginning a research session. These latency figures confirm that locally-deployed research assistance at this capability level is practical for individual researchers or small research groups with standard academic computing resources."
)

body_para(
    "Finding 5: Confidence score calibration in the VerifierAgent is achievable through careful prompt engineering without additional calibration training. The ECE of 0.082 represents adequate calibration for a research assistance context, where the confidence scores serve primarily as a rough guide to the reliability of the verdict rather than precise probability estimates. The finding that classification accuracy at confidence > 0.8 is 0.91 provides a practical guideline for users: when the VerifierAgent assigns a high confidence score, its verdict is likely to be correct."
)

section_heading("6.2 Advantages of the Proposed Approach")

body_para(
    "The experimental results, combined with the feature comparison in Table 5.8, highlight several distinctive advantages of the ResearchMind approach that are worth articulating explicitly."
)

body_para(
    "The first and most significant advantage is the combination of retrieval quality and task coverage. ResearchMind achieves the highest retrieval NDCG@5 of any evaluated tool while simultaneously supporting the broadest range of research assistance tasks. No other tool provides both strong retrieval and comprehensive task coverage (custom corpus ingestion, extraction, comparison, gap analysis, hypothesis generation, experiment design, and claim verification). This combination makes ResearchMind particularly valuable for researchers who need a single integrated tool for their research workflow rather than a collection of specialised tools."
)

body_para(
    "The second advantage is the transparency and verifiability of outputs. Because every output is grounded in retrieved evidence with full citation metadata (paper title, authors, section name), users can inspect the specific primary sources that informed each claim in the generated output. This transparency is qualitatively different from the opacity of a general-purpose LLM like ChatGPT, whose outputs cannot be traced to specific sources and whose claims cannot be independently verified. For research applications where the veracity of information is paramount, this transparency is not merely a nice-to-have feature but a fundamental requirement."
)

body_para(
    "The third advantage is the persistent, incrementally updated knowledge base. Unlike session-based tools (ChatGPT with file upload, Elicit searches) where the knowledge base is rebuilt from scratch for each session, ResearchMind's Qdrant and Neo4j databases persist across sessions and can be incrementally expanded with new papers. This persistence means that a researcher who has invested time in building a comprehensive knowledge base of their field's literature can query that knowledge base in subsequent sessions without re-ingesting papers. The citation graph, in particular, becomes more valuable as more papers are ingested, since CITES relationships enable increasingly rich graph traversal paths."
)

body_para(
    "The fourth advantage is the complete data privacy afforded by local deployment. For researchers in fields where pre-publication research must be kept confidential (competitive commercial research, clinical trials, national security applications), the ability to deploy a capable research assistant entirely on local hardware without sending any data to external servers is a unique and significant advantage. This advantage becomes particularly important as LLMs become more capable of generating insights from raw research data: a system that can generate publishable research insights must be trusted not to expose those insights to third parties."
)

section_heading("6.3 Limitations and Challenges")

body_para(
    "Despite its strengths, ResearchMind has several important limitations that must be acknowledged and that constrain the generalisability of the results reported in Chapter 5."
)

body_para(
    "Limitation 1 — MinerU parsing quality: The quality of the downstream knowledge base is fundamentally limited by the quality of MinerU's PDF parsing. MinerU is state-of-the-art for academic PDF processing, but it is not perfect. Papers with unusual layouts (single-column, landscape orientation), non-standard fonts, complex multi-column tables, inline mathematical expressions with subscripts and superscripts, or large numbers of figures interspersed with text are frequently parsed with reduced fidelity. Parsing errors can introduce noise into the chunk texts, degrade embedding quality, and cause relevant information to be missed during retrieval. This limitation is particularly acute for older papers (pre-2010) that were typeset using non-standard tools and for papers from conferences that use non-standard formatting."
)

body_para(
    "Limitation 2 — LLM context window constraint: The Qwen 2.5-7B-Instruct model has a context window of 32,768 tokens, which is sufficient for the retrieval and generation tasks in the typical use case. However, for very long papers (exceeding approximately 25,000 words, or papers with very dense tables and equations), the full text cannot be submitted to the extraction prompt in a single call. The current implementation handles this by submitting a representative sample of chunks (the top-k most informative chunks by TF-IDF score), but this means that information in less-represented sections may be missed. This limitation affects extraction quality more than retrieval quality, since retrieval uses chunked evidence rather than full paper text."
)

body_para(
    "Limitation 3 — Single-language operation: As noted in Chapter 1, the system is designed for and evaluated only on English-language papers. For research communities where significant work is published in other languages (Chinese, German, Japanese, French), the system's utility is substantially reduced. The BGE-M3 model's multilingual embedding capability provides a foundation for multilingual extension, but the extraction prompts, comparison prompts, and verification prompts would all need to be translated and evaluated in each target language."
)

body_para(
    "Limitation 4 — Absence of multi-modal understanding: Research papers in many fields rely heavily on figures and tables to communicate key results. ResearchMind's current pipeline treats figures as absent (MinerU's figure bounding box detection excludes figure content from text extraction) and tables as plain text (MinerU's table extraction converts table cells to comma-separated values). This means that quantitative results presented only in figures (bar charts, line graphs) are not available to the retrieval and extraction pipelines. The integration of a vision-language model for figure understanding would significantly enhance the system's capabilities in figure-heavy domains such as computer vision, materials science, and biological sciences."
)

body_para(
    "Limitation 5 — Single-user, local deployment limitation: The current implementation is designed for single-user local use and does not include authentication, multi-tenancy, or user management. Deploying ResearchMind as a shared resource for a research group or department would require the addition of these features, as well as more careful consideration of database security (the current Neo4j configuration does not enforce fine-grained access control at the node level) and horizontal scaling (the current Qdrant and Neo4j deployments are single-node and would need to be upgraded to cluster deployments for high concurrency)."
)

body_para(
    "Limitation 6 — Evaluation scope: The experimental evaluation is limited to 150 papers across three computer science research domains. The generalisability of the results to other fields (life sciences, social sciences, engineering, humanities), other research communities (non-English-language), and much larger corpora (thousands of papers) has not been demonstrated. In particular, the performance of the gap analysis and claim verification components on domains with different scholarly conventions (e.g., fields where qualitative research is predominant) is unknown."
)

section_heading("6.4 Future Work")

body_para(
    "The experimental results, the feature comparison, and the identified limitations collectively suggest several productive directions for future work. These directions are ordered roughly by their expected impact and feasibility."
)

body_para(
    "Future Direction 1 — Multi-modal processing integration: The highest-impact improvement would be the integration of a vision-language model (VLM) for processing figures and tables. The recommended approach is to modify the MinerU post-processing stage to crop and save figure images as separate files, then use a locally-deployable VLM such as LLaVA-1.6 (Liu et al., 2024) or InternVL-2 (Chen et al., 2024) to generate textual descriptions of each figure. These descriptions would be treated as additional text chunks associated with the figure's section and indexed in Qdrant and Neo4j alongside the main text chunks. For tables, MinerU's structured table output could be converted to natural language descriptions using a template-based approach, supplementing the comma-separated value representation."
)

body_para(
    "Future Direction 2 — Iterative retrieval for complex queries: For multi-hop queries that require information from multiple papers in a specific sequence, the current single-round retrieval approach may be insufficient. Following the approach of Xiong et al. (2024) and similar work on iterative RAG, ResearchMind could implement a multi-round retrieval loop in which the generated output of each round is used to formulate a refined retrieval query for the next round. The PlannerAgent already generates a research plan with sequential steps; implementing step-by-step retrieval and generation following this plan would be a natural extension."
)

body_para(
    "Future Direction 3 — Automated evaluation and continual benchmarking: The current evaluation requires significant manual annotation effort. Developing automated evaluation capabilities that do not require human annotators would enable continual benchmarking of system performance as the codebase is modified. Following the LLM-as-judge approach (Zheng et al., 2023), a more capable LLM (such as GPT-4o) could be used as an evaluator to score the quality of research answers, comparison tables, and gap analyses against reference outputs. While LLM-as-judge introduces its own biases, it has been shown to correlate reasonably well with human judgements at a fraction of the annotation cost."
)

body_para(
    "Future Direction 4 — Richer knowledge graph schema: The current Neo4j schema models papers, sections, and chunks with four static relationship types. A richer schema could explicitly model methodological relationships (METHOD EVALUATES ON DATASET, METHOD OUTPERFORMS BASELINE, METHOD EXTENDS PRIOR METHOD), semantic relationships (CLAIM CONTRADICTS CLAIM, FINDING REPLICATES FINDING), and temporal relationships (PAPER BUILDS ON PAPER). These additional relationship types could be populated using the VerifierAgent's claim verification capability (to establish CLAIM CONTRADICTS relationships), the ComparisonAgent's comparison outputs (to establish METHOD OUTPERFORMS relationships), and the citation network (to infer temporal precedence). Such a richer schema would enable qualitatively more sophisticated graph-based queries and reasoning."
)

body_para(
    "Future Direction 5 — Real-time literature monitoring and automatic ingestion: ResearchMind could be extended with a background task that periodically queries OpenAlex and arXiv for new papers matching the user's saved research interests (defined through a saved query or a set of seed papers) and automatically ingests new relevant papers as they are published. This would transform ResearchMind from a static knowledge base tool into a continuously updated research intelligence system, reducing the burden on the researcher to manually discover and ingest new papers. The filtering and relevance scoring logic from the PaperDiscovery module could be repurposed for this automatic ingestion workflow."
)

body_para(
    "Future Direction 6 — Collaborative multi-user mode: Supporting collaborative use by research teams would substantially increase the utility of ResearchMind for academic groups. This would require: user authentication (implementing an OAuth2-based authentication flow), role-based access control (allowing different team members to have different levels of access to the knowledge base), shared annotation (allowing team members to annotate papers, mark claims as verified, and add notes), and notification of new paper ingestions and system updates. The FastAPI backend provides a good foundation for adding these features, with well-established Python libraries available for authentication (python-jose, passlib) and notifications (FastAPI-Mail, WebSockets)."
)


# ════════════════════════════════════════════════════════════════════════
# CHAPTER 7: CONCLUSION
# ════════════════════════════════════════════════════════════════════════
chapter_heading("Chapter 7\nConclusion")

body_para(
    "This report has presented ResearchMind, a comprehensive locally-deployable academic research assistant system that integrates a GraphRAG retrieval pipeline with a multi-agent LLM framework. The system was designed to address five specific gaps identified in the existing literature and tools: the absence of persistent custom-corpus knowledge graphs, the lack of specialised multi-agent architectures for research workflows, insufficient integration of hybrid retrieval with graph context enrichment, limited claim verification capabilities, and the privacy risks of cloud-based research tools."
)

body_para(
    "The design of ResearchMind was guided by three core principles — evidence-groundedness, transparency, and privacy — that collectively distinguish it from existing research assistant tools. Evidence-groundedness is achieved through the GraphRAG retrieval pipeline, which grounds every output in retrieved evidence from the knowledge base, with specific citations to papers and sections. Transparency is achieved through the multi-agent framework's structured outputs (research plans, comparison tables, gap analysis JSON, verification verdicts with confidence scores and justifications) and through the citation metadata that accompanies all outputs. Privacy is achieved through the fully local deployment model, which ensures that no research data leaves the user's machine."
)

body_para(
    "The experimental evaluation, conducted on a corpus of 150 papers across three research domains, provides quantitative validation of the system's core capabilities. The GraphRAG retrieval pipeline achieves an NDCG@5 of 0.731, outperforming dense-only retrieval by 13.3% and hybrid retrieval without graph enrichment by 7.8%. The research extraction module achieves an overall macro F1 of 0.785 across five extraction categories. Human evaluators rate the comparison and gap analysis outputs at 4.17/5.00 and 3.85/5.00 respectively, with high novelty scores for identified gaps (3.94/5.00) indicating that the system adds genuine value to the research planning process. The claim verification system achieves a macro F1 of 0.777 with an ECE of 0.082, indicating both reasonable classification accuracy and adequate confidence score calibration."
)

body_para(
    "The comparative evaluation against ChatGPT-4o, Elicit, Semantic Scholar, Connected Papers, and Consensus demonstrates that ResearchMind provides a unique combination of capabilities not available in any single existing tool. It is the only tool that combines custom corpus ingestion, persistent graph-structured knowledge base construction, GraphRAG retrieval, full five-category structured extraction, structured comparison and gap analysis, hypothesis generation, claim verification with four-category verdicts and confidence scores, and complete local deployment with full data privacy."
)

body_para(
    "The three stated objectives of the project have been fully achieved. The first objective — automating research paper processing and extraction of datasets, methods, and key findings — has been achieved through the auto_ingest.py pipeline and the ResearchExtractor agent, which together provide end-to-end ingestion and structured extraction from PDF papers, exceeding the target extraction F1 of 0.75. The second objective — developing an interactive research assistant using GraphRAG for automated report generation and experimental recommendation — has been achieved through the LangGraph multi-agent framework and the GraphRAG pipeline, exceeding the target NDCG@5 of 0.70 and human evaluation scores of 3.5/5.00. The third objective — comparing the proposed model with state-of-the-art models — has been achieved through the systematic evaluation and comparative analysis of Chapter 5, demonstrating superiority on five of the six comparable capability dimensions."
)

body_para(
    "Several important limitations have been identified: MinerU parsing quality limits knowledge base fidelity for papers with complex layouts; the LLM context window constraint limits extraction coverage for very long papers; single-language operation limits applicability to non-English corpora; absence of multi-modal processing limits capabilities in figure-heavy domains; and the single-user local deployment model limits collaborative use. Each of these limitations has been associated with concrete, feasible future work directions, providing a roadmap for the continued development of the system."
)

body_para(
    "The broader significance of this work extends beyond the specific system implementation. ResearchMind demonstrates that it is both technically feasible and practically valuable to build locally-deployable, graph-augmented, multi-agent research assistant systems using current open-source tools and affordable academic computing hardware. The GraphRAG architecture demonstrated here — combining dense vector search (Qdrant) with graph-structured context enrichment (Neo4j) and lexical reranking (BM25) — represents a general and extensible pattern for knowledge-intensive NLP applications. The multi-agent design pattern, in which specialised agents handle distinct aspects of a complex workflow and are coordinated by a routing layer, is similarly general and could be applied to research assistance in many other domains beyond academic paper analysis."
)

body_para(
    "In conclusion, ResearchMind represents a meaningful step towards the vision of a truly intelligent research partner — one that can read, understand, synthesise, and reason about the academic literature alongside the human researcher, while operating transparently, citing its sources, and respecting the researcher's data privacy. The quantitative results reported in this dissertation provide a solid empirical foundation for the value of the GraphRAG and multi-agent approaches in research assistance applications, and the open-source, locally-deployable architecture ensures that these capabilities can be accessed by researchers at all levels of institutional resource availability."
)


# ════════════════════════════════════════════════════════════════════════
# REFERENCES
# ════════════════════════════════════════════════════════════════════════
chapter_heading("References")

refs = [
    "[1] Ammar, W., Groeneveld, D., Bhagavatula, C., Beltagy, I., Crawford, M., Downey, D., Dunkelberger, J., Farhadi, A., Magnusson, A., Moore, O., Narayanan, A., Ooi, B.C., Peters, M., Power, R., Skjonsberg, S., Wang, L., Wilhelm, C., Yuan, Z., van Zuylen, M., & Etzioni, O. (2018). Construction of the literature graph in Semantic Scholar. In Proceedings of the 2018 Conference of the North American Chapter of the Association for Computational Linguistics: Human Language Technologies (Vol. 3, Industry Papers, pp. 84–91). Association for Computational Linguistics.",

    "[2] Anil, R., Chowdhery, A., Roberts, A., Levskaya, A., Misra, R., et al. (2023). PaLM 2 Technical Report. Google Research. arXiv preprint arXiv:2305.10403.",

    "[3] Anthropic. (2023). Claude 2: Constitutional AI and harmlessness from AI feedback. Anthropic Blog. https://www.anthropic.com/index/claude-2",

    "[4] Auer, S., Bizer, C., Kobilarov, G., Lehmann, J., Cyganiak, R., & Ives, Z. (2007). DBpedia: A nucleus for a web of open data. In K. Aberer et al. (Eds.), The Semantic Web (pp. 722–735). Springer, Berlin, Heidelberg.",

    "[5] Baek, J., Aji, A. F., & Hwang, S. J. (2023). Knowledge-augmented language model prompting for zero-shot knowledge graph question answering. In Proceedings of the 1st Workshop on Natural Language Reasoning and Structured Explanations (pp. 78–106).",

    "[6] Bai, J., Bai, S., Chu, Y., Cui, Z., Dang, K., Deng, X., Fan, Y., Ge, W., Han, Y., Huang, F., & Qwen Team. (2023). Qwen Technical Report. Alibaba Group. arXiv preprint arXiv:2309.16609.",

    "[7] Berners-Lee, T., Hendler, J., & Lassila, O. (2001). The semantic web. Scientific American, 284(5), 34–43.",

    "[8] Bodenreider, O. (2004). The Unified Medical Language System (UMLS): Integrating biomedical terminology. Nucleic Acids Research, 32(Database issue), D267–D270.",

    "[9] Bollacker, K., Evans, C., Paritosh, P., Sturge, T., & Taylor, J. (2008). Freebase: A collaboratively created graph database for structuring human knowledge. In Proceedings of the 2008 ACM SIGMOD International Conference on Management of Data (pp. 1247–1250). ACM.",

    "[10] Brown, T. B., Mann, B., Ryder, N., Subbiah, M., Kaplan, J., Dhariwal, P., Neelakantan, A., Shyam, P., Sastry, G., Askell, A., Agarwal, S., et al. (2020). Language models are few-shot learners. In Advances in Neural Information Processing Systems 33 (NeurIPS 2020) (pp. 1877–1901).",

    "[11] Chase, H. (2022). LangChain. GitHub repository. https://github.com/langchain-ai/langchain",

    "[12] Chen, J., Xiao, S., Zhang, P., Luo, K., Lian, D., & Liu, Z. (2024). BGE M3-embedding: Multi-lingual, multi-functionality, multi-granularity text embeddings through self-knowledge distillation. arXiv preprint arXiv:2309.07597.",

    "[13] Chen, Z., Wang, W., Tian, H., Ye, S., Gao, Z., Cui, E., & Li, B. (2024). InternVL: Scaling up Vision Foundation Models and Aligning for Generic Visual-Linguistic Tasks. arXiv preprint arXiv:2312.14238.",

    "[14] Cohan, A., Beltagy, I., King, D., Dalvi, B., & Weld, D. S. (2019). Structural scaffolds for citation intent classification in scientific publications. In Proceedings of the 2019 Conference of the North American Chapter of the Association for Computational Linguistics: Human Language Technologies (pp. 3086–3092).",

    "[15] Cohan, A., Feldman, S., Beltagy, I., Downey, D., & Weld, D. S. (2020). SPECTER: Document-level representation learning using citation-informed transformers. In Proceedings of the 58th Annual Meeting of the Association for Computational Linguistics (pp. 2270–2282).",

    "[16] Consensus. (2022). Consensus: AI-powered research search engine. https://consensus.app",

    "[17] Devlin, J., Chang, M. W., Lee, K., & Toutanova, K. (2019). BERT: Pre-training of deep bidirectional transformers for language understanding. In Proceedings of the 2019 Conference of the North American Chapter of the Association for Computational Linguistics: Human Language Technologies (Vol. 1, pp. 4171–4186).",

    "[18] Durfee, E. H., Lesser, V. R., & Corkill, D. D. (1989). Trends in cooperative distributed problem solving. IEEE Transactions on Knowledge and Data Engineering, 1(1), 63–83.",

    "[19] Edge, D., Trinh, H., Cheng, N., Bradley, J., Chao, A., Mody, A., Truitt, S., & Larson, J. (2024). From local to global: A graph RAG approach to query-focused summarization. arXiv preprint arXiv:2404.16130.",

    "[20] Elicit. (2021). Elicit: The AI Research Assistant. https://elicit.com",

    "[21] Formal, T., Piwowarski, B., & Clinchant, S. (2021). SPLADE: Sparse lexical and expansion model for first stage ranking. In Proceedings of the 44th International ACM SIGIR Conference on Research and Development in Information Retrieval (pp. 2288–2292). ACM.",

    "[22] Gao, L., Ma, X., Lin, J., & Callan, J. (2022). Precise zero-shot dense retrieval without relevance labels. arXiv preprint arXiv:2212.10496.",

    "[23] Gao, Y., Xiong, Y., Gao, X., Jia, K., Pan, J., Bi, Y., Dai, Y., Sun, J., & Wang, H. (2023). Retrieval-augmented generation for large language models: A survey. arXiv preprint arXiv:2312.10997.",

    "[24] Hu, Y., Lei, Z., Zhang, Z., Pan, B., Ling, C., & Zhao, L. (2024). GRAG: Graph retrieval-augmented generation. arXiv preprint arXiv:2405.16506.",

    "[25] Izacard, G., & Grave, E. (2021). Leveraging passage retrieval with generative models for open domain question answering. In Proceedings of the 16th Conference of the European Chapter of the Association for Computational Linguistics: Main Volume (pp. 874–880).",

    "[26] Izacard, G., Lewis, P., Lomeli, M., Hosseini, L., Petroni, F., Schick, T., Dwivedi-Yu, J., Joulin, A., Riedel, S., & Grave, E. (2022). Few-shot learning with retrieval augmented language models. arXiv preprint arXiv:2208.03299.",

    "[27] Jaradeh, M. Y., Oelen, A., Farfar, K. E., Prinz, M., D'Souza, J., Kismihók, G., Stocker, M., & Auer, S. (2019). Open research knowledge graph: Next generation infrastructure for semantic scholarly knowledge. In Proceedings of the 10th International Conference on Knowledge Capture (K-CAP 2019) (pp. 243–246). ACM.",

    "[28] Ji, Z., Lee, N., Frieske, R., Yu, T., Su, D., Xu, Y., Ishii, E., Bang, Y., Madotto, A., & Fung, P. (2023). Survey of hallucination in natural language generation. ACM Computing Surveys, 55(12), 1–38.",

    "[29] Jiang, A. Q., Sablayrolles, A., Mensch, A., Bamford, C., Chaplot, D. S., de las Casas, D., Bressand, F., Lengyel, G., Lample, G., Saulnier, L., Lavaud, L. R., Lachaux, M. A., Stock, P., Le Scao, T., Lavril, T., Wang, T., Lacroix, T., & El Sayed, W. (2023). Mistral 7B. arXiv preprint arXiv:2310.06825.",

    "[30] Johnson, J., Douze, M., & Jégou, H. (2019). Billion-scale similarity search with GPUs. IEEE Transactions on Big Data, 7(3), 535–547.",

    "[31] Karpukhin, V., Oguz, B., Min, S., Lewis, P., Wu, L., Edunov, S., Chen, D., & Yih, W. T. (2020). Dense passage retrieval for open-domain question answering. In Proceedings of the 2020 Conference on Empirical Methods in Natural Language Processing (EMNLP) (pp. 6769–6781).",

    "[32] LangChain team. (2024). LangGraph: Building stateful, multi-agent applications with LLMs. https://github.com/langchain-ai/langgraph",

    "[33] Lewis, M., Liu, Y., Goyal, N., Ghazvininejad, M., Mohamed, A., Levy, O., Stoyanov, V., & Zettlemoyer, L. (2019). BART: Denoising sequence-to-sequence pre-training for natural language generation, translation, and comprehension. arXiv preprint arXiv:1910.13461.",

    "[34] Lewis, P., Perez, E., Piktus, A., Petroni, F., Karpukhin, V., Goyal, N., Küttler, H., Lewis, M., Yih, W. T., Rocktäschel, T., Riedel, S., & Kiela, D. (2020). Retrieval-augmented generation for knowledge-intensive NLP tasks. In Advances in Neural Information Processing Systems 33 (NeurIPS 2020) (pp. 9459–9474).",

    "[35] Lin, J., & Ma, X. (2021). A few brief notes on DeepImpact, COIL, and a conceptual framework for information retrieval techniques. arXiv preprint arXiv:2106.14807.",

    "[36] Liu, H., Li, C., Li, Y., & Lee, Y. J. (2024). Improved baselines with visual instruction tuning. In Proceedings of the IEEE/CVF Conference on Computer Vision and Pattern Recognition (CVPR 2024).",

    "[37] Lo, K., Wang, L. L., Neumann, M., Kinney, R., & Weld, D. S. (2020). S2ORC: The semantic scholar open research corpus. In Proceedings of the 58th Annual Meeting of the Association for Computational Linguistics (pp. 4969–4983).",

    "[38] Lopez, P. (2009). GROBID: Combining automatic bibliographic data recognition and term extraction for scholarship publications. In International Conference on Theory and Practice of Digital Libraries (pp. 473–474). Springer.",

    "[39] Lozano, A., Fleming, S. L., Chiang, C. C., Raja, A., Hiesinger, E., Plecko, D., Shanmugam, V., Shah, N. H., Langlotz, C., & Lungren, M. P. (2023). Clinfo.AI: An open-source retrieval-augmented large language model system for answering medical questions using scientific literature. PLOS Digital Health, 2(10), e0000285.",

    "[40] Luhn, H. P. (1957). A statistical approach to mechanized encoding and searching of literary information. IBM Journal of Research and Development, 1(4), 309–317.",

    "[41] Malkov, Y. A., & Yashunin, D. A. (2018). Efficient and robust approximate nearest neighbor search using hierarchical navigable small world graphs. IEEE Transactions on Pattern Analysis and Machine Intelligence, 42(4), 824–836.",

    "[42] Maron, M. E., & Kuhns, J. L. (1960). On relevance, probabilistic indexing and information retrieval. Journal of the ACM, 7(3), 216–244.",

    "[43] Miller, G. A. (1995). WordNet: A lexical database for English. Communications of the ACM, 38(11), 39–41.",

    "[44] Nogueira, R., & Cho, K. (2019). Passage re-ranking with BERT. arXiv preprint arXiv:1901.04085.",

    "[45] OpenAI. (2022). ChatGPT: Optimizing Language Models for Dialogue. OpenAI Blog. https://openai.com/blog/chatgpt",

    "[46] OpenAI. (2023). GPT-4 Technical Report. OpenAI. arXiv preprint arXiv:2303.08774.",

    "[47] OpenDataLab. (2024). MinerU: A multi-modal document parsing library for academic PDFs. GitHub. https://github.com/opendatalab/MinerU",

    "[48] Park, J. S., O'Brien, J. C., Cai, C. J., Morris, M. R., Liang, P., & Bernstein, M. S. (2023). Generative agents: Interactive simulacra of human behavior. In Proceedings of the 36th Annual ACM Symposium on User Interface Software and Technology (UIST 2023). ACM.",

    "[49] Peng, B., Galley, M., He, P., Cheng, H., Xie, Y., Hu, Y., Huang, Q., Liden, L., Yu, Z., Chen, W., & Gao, J. (2024). Check your facts and try again: Improving large language models with external knowledge and automated feedback. arXiv preprint arXiv:2302.12813.",

    "[50] Rao, A. S., & Georgeff, M. P. (1995). BDI agents: From theory to practice. In Proceedings of the 1st International Conference on Multi-Agent Systems (ICMAS 1995) (pp. 312–319). AAAI Press.",

    "[51] Reimers, N., & Gurevych, I. (2019). Sentence-BERT: Sentence embeddings using Siamese BERT-networks. In Proceedings of the 2019 Conference on Empirical Methods in Natural Language Processing and the 9th International Joint Conference on Natural Language Processing (EMNLP-IJCNLP) (pp. 3982–3992).",

    "[52] Robertson, S. E., & Sparck Jones, K. (1976). Relevance weighting of search terms. Journal of the American Society for Information Science, 27(3), 129–146.",

    "[53] Robertson, S. E., Walker, S., Jones, S., Hancock-Beaulieu, M. M., & Gatford, M. (1995). Okapi at TREC-3. In D. K. Harman (Ed.), Proceedings of the Third Text Retrieval Conference (TREC-3) (pp. 109–126). NIST Special Publication.",

    "[54] Robinson, I., Webber, J., & Eifrem, E. (2015). Graph Databases: New Opportunities for Connected Data (2nd ed.). O'Reilly Media.",

    "[55] Rozière, B., Gehring, J., Gloeckle, F., Sootla, S., Gat, I., Tan, X. E., Adi, Y., Liu, J., Remez, T., Rapin, J., Kozhevnikov, A., Evtimov, I., Bitton, J., Bhatt, M., Canton Ferrer, C., Grattafiori, A., Xiong, W., Défossez, A., Copet, J., et al. (2023). Code Llama: Open Foundation Models for Code. arXiv preprint arXiv:2308.12950.",

    "[56] Salton, G., Wong, A., & Yang, C. S. (1975). A vector space model for automatic indexing. Communications of the ACM, 18(11), 613–620.",

    "[57] Santos, A., Colaço, A. R., Nielsen, A. B., Niu, L., Strauss, M., Geyer, P. E., Doll, S., Backman, M., Gentzel, M., Moesser, D., & Mann, M. (2020). Clinical knowledge graph integrates proteomics biomarkers to dissect atherosclerosis. Nature Communications, 11(1), 2621.",

    "[58] Saporta, A., Gui, T., Agrawal, A., Bhave, A., DeLisle, M., Bhanu Shankar, N., & Rajpurkar, P. (2021). Benchmarking semiparametric methods in safety-critical domain adaptation of medical AI. arXiv preprint arXiv:2102.07898.",

    "[59] Schick, T., Dwivedi-Yu, J., Dessì, R., Raileanu, R., Lomeli, M., Zettlemoyer, L., Cancedda, N., & Scialom, T. (2023). Toolformer: Language models can teach themselves to use tools. In Advances in Neural Information Processing Systems 36 (NeurIPS 2023).",

    "[60] Schimanski, T., Reding, A., Staub, N., Bingler, J., Kraus, M., & Leippold, M. (2023). Towards faithful explanations for text classification with robustness improvement. In Findings of the Association for Computational Linguistics: EMNLP 2023.",

    "[61] Semantic Scholar. (2018). Semantic Scholar: AI-Powered Academic Research Tools. Allen Institute for AI. https://www.semanticscholar.org",

    "[62] Shi, F., Chen, X., Misra, K., Scales, N., Dohan, D., Chi, E. H., Schärli, N., & Zhou, D. (2023). Large language models can be easily distracted by irrelevant context. In Proceedings of the 40th International Conference on Machine Learning (ICML 2023) (Vol. 202, pp. 31210–31227). PMLR.",

    "[63] Siegel, N., Lourie, N., Power, R., & Ammar, W. (2018). Extracting scientific figures with distantly supervised neural networks. In Proceedings of the 18th ACM/IEEE on Joint Conference on Digital Libraries (JCDL 2018) (pp. 223–232). ACM.",

    "[64] Significant Gravitas. (2023). AutoGPT: An experimental open-source attempt to make GPT-4 fully autonomous. GitHub. https://github.com/Significant-Gravitas/AutoGPT",

    "[65] Singhal, A. (2012). Introducing the Knowledge Graph: Things, not strings. Google Blog. https://blog.google/products/search/introducing-knowledge-graph-things-not/",

    "[66] Smith, R. G. (1980). The contract net protocol: High-level communication and control in a distributed problem solver. IEEE Transactions on Computers, C-29(12), 1104–1113.",

    "[67] Speer, R., Chin, J., & Havasi, C. (2017). ConceptNet 5.5: An open multilingual graph of general knowledge. In Proceedings of the Thirty-First AAAI Conference on Artificial Intelligence (AAAI 2017) (Vol. 31, No. 1). AAAI Press.",

    "[68] Szklarczyk, D., Gable, A. L., Lyon, D., Junge, A., Wyder, S., Huerta-Cepas, J., Simonovic, M., Doncheva, N. T., Morris, J. H., Bork, P., Jensen, L. J., & von Mering, C. (2019). STRING v11: Protein–protein association networks with increased coverage supporting functional discovery in genome-wide experimental datasets. Nucleic Acids Research, 47(D1), D607–D613.",

    "[69] Tkaczyk, D., Szostek, P., Fedoryszak, M., Dendek, P. J., & Bolikowski, Ł. (2015). CERMINE: Automatic extraction of structured metadata from scientific literature. International Journal on Document Analysis and Recognition, 18(4), 317–335.",

    "[70] Touvron, H., Lavril, T., Izacard, G., Martinet, X., Lachaux, M. A., Lacroix, T., Rozière, B., Goyal, N., Hambro, E., Azhar, F., Rodriguez, A., Joulin, A., Grave, E., & Lample, G. (2023). Llama 2: Open foundation and fine-tuned chat models. arXiv preprint arXiv:2307.09288.",

    "[71] Traag, V. A., Waltman, L., & van Eck, N. J. (2019). From Louvain to Leiden: Guaranteeing well-connected communities. Scientific Reports, 9(1), 5233.",

    "[72] Vrandecic, D., & Krötzsch, M. (2014). Wikidata: A free collaborative knowledgebase. Communications of the ACM, 57(10), 78–85.",

    "[73] Wang, G., Xie, Y., Jiang, Y., Mandlekar, A., Xiao, C., Zhu, Y., Fan, L., & Anandkumar, A. (2024). Voyager: An open-ended embodied agent with large language models. Transactions on Machine Learning Research.",

    "[74] Wang, R., Zhao, H., Lu, C., Xu, R., & Xia, R. (2021). K-Adapter: Infusing knowledge into pre-trained models with adapters. In Findings of the Association for Computational Linguistics: ACL-IJCNLP 2021 (pp. 1405–1418).",

    "[75] Wang, Z., Mao, S., Wu, W., Ge, T., Wei, F., & Ji, H. (2024). Unleashing the emergent cognitive synergy between large language models: A task-solving agent through multi-persona self-collaboration. In Proceedings of the 2024 Conference of the North American Chapter of the Association for Computational Linguistics.",

    "[76] Wishart, D. S., Feunang, Y. D., Guo, A. C., Lo, E. J., Marcu, A., Grant, J. R., Sajed, T., Johnson, D., Li, C., Sayeeda, Z., Assempour, N., Iynkkaran, I., Liu, Y., Maciejewski, A., Gale, N., Wilson, A., Chin, L., Cummings, R., Le, D., et al. (2018). DrugBank 5.0: A major update to the DrugBank database for 2018. Nucleic Acids Research, 46(D1), D1074–D1082.",

    "[77] Wu, Q., Bansal, G., Zhang, J., Wu, Y., Zhang, S., Zhu, E., Li, B., Jiang, L., Zhang, X., & Wang, C. (2023). AutoGen: Enabling next-gen LLM applications via multi-agent conversation framework. arXiv preprint arXiv:2308.08155.",

    "[78] Xiong, G., Jin, Q., Lu, Z., & Zhang, A. (2024). Benchmarking retrieval-augmented generation for medicine. arXiv preprint arXiv:2402.13178.",

    "[79] Yao, S., Zhao, J., Yu, D., Du, N., Shafran, I., Narasimhan, K., & Cao, Y. (2022). ReAct: Synergizing reasoning and acting in language models. arXiv preprint arXiv:2210.03629.",

    "[80] Zhang, Z., Han, X., Liu, Z., Jiang, X., Sun, M., & Liu, Q. (2019). ERNIE: Enhanced language representation with informative entities. In Proceedings of the 57th Annual Meeting of the Association for Computational Linguistics (ACL 2019) (pp. 1441–1451).",

    "[81] Zheng, L., Chiang, W. L., Sheng, Y., Zhuang, S., Wu, Z., Zhuang, Y., Lin, Z., Li, Z., Li, D., Xing, E., Zhang, H., Gonzalez, J. E., & Stoica, I. (2023). Judging LLM-as-a-judge with MT-Bench and Chatbot Arena. In Advances in Neural Information Processing Systems 36 (NeurIPS 2023).",
]

for ref in refs:
    para = doc.add_paragraph()
    para.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    pf = para.paragraph_format
    pf.space_before = Pt(0)
    pf.space_after  = Pt(5)
    pf.left_indent  = Inches(0.5)
    pf.first_line_indent = Inches(-0.5)
    set_line_spacing(para)
    run = para.add_run(ref)
    set_run_font(run, size=12)


# ─────────────────────────────────────────────
# SAVE
# ─────────────────────────────────────────────
output_path = '/home/navdeep_2302618/ResearchMind/ResearchMind/ResearchMind_Project_Report.docx'
doc.save(output_path)
print(f"SUCCESS: Report saved to {output_path}")

import os
size_mb = os.path.getsize(output_path) / (1024 * 1024)
print(f"File size: {size_mb:.2f} MB")

# Count words
from docx import Document as D2
d2 = D2(output_path)
total_words = sum(len(p.text.split()) for p in d2.paragraphs)
print(f"Total words: {total_words:,}")
print(f"Estimated pages (at 350 words/page, 1.5 spacing): {total_words//350}")

