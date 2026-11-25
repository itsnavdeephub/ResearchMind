#!/usr/bin/env python3
"""
Generate publication-quality diagrams for:
1. Database Entity-Relationship (E-R) Diagram
2. Neo4j Graph Topological Schema Diagram
3. Unified Combined Schema Diagram
"""

import os
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.patches as patches
from matplotlib.patches import FancyBboxPatch, ArrowStyle

OUTPUT_DIR = "/home/navdeep_2302618/ResearchMind/ResearchMind/report_assets"
os.makedirs(OUTPUT_DIR, exist_ok=True)

# ---------------------------------------------------------------------------
# 1. Dedicated Database Entity-Relationship (E-R) Diagram
# ---------------------------------------------------------------------------
def generate_er_diagram():
    fig, ax = plt.subplots(figsize=(14, 9.5), dpi=300)
    ax.set_facecolor('#ffffff')
    fig.patch.set_facecolor('#ffffff')

    # Title & Subtitle Banner
    ax.text(7.0, 9.0, "ResearchMind: Database Entity-Relationship (E-R) Schema",
            ha='center', va='center', fontsize=15, fontweight='bold', color='#0f172a')
    ax.text(7.0, 8.65, "Logical Data Model across Relational Registry, Extraction Records, and Vector Store Payloads",
            ha='center', va='center', fontsize=9.5, fontstyle='italic', color='#475569')

    # Helper function to draw an entity table box
    def draw_entity(x, y, w, h, title, pk_list, fk_list, attr_list, header_color, border_color):
        # Card background & border
        card = FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.08",
                              facecolor='#ffffff', edgecolor=border_color, lw=1.8, zorder=2)
        ax.add_patch(card)
        
        # Header banner
        header_h = 0.55
        header = FancyBboxPatch((x, y + h - header_h), w, header_h, boxstyle="round,pad=0.08",
                                facecolor=header_color, edgecolor=border_color, lw=1.8, zorder=3)
        ax.add_patch(header)
        ax.text(x + w / 2, y + h - header_h / 2, title,
                ha='center', va='center', fontsize=10, fontweight='bold', color='#ffffff', zorder=4)

        # Content lines
        curr_y = y + h - header_h - 0.22
        line_spacing = 0.22
        
        # PKs
        for pk in pk_list:
            ax.text(x + 0.15, curr_y, "[PK]", fontsize=7.5, fontweight='bold', color='#b91c1c', zorder=4)
            ax.text(x + 0.65, curr_y, pk, fontsize=8, fontweight='bold', color='#0f172a', zorder=4)
            curr_y -= line_spacing
            
        # FKs
        for fk in fk_list:
            ax.text(x + 0.15, curr_y, "[FK]", fontsize=7.5, fontweight='bold', color='#2563eb', zorder=4)
            ax.text(x + 0.65, curr_y, fk, fontsize=8, fontweight='semibold', color='#1e293b', zorder=4)
            curr_y -= line_spacing

        # Regular attributes
        for attr in attr_list:
            ax.text(x + 0.25, curr_y, "*", fontsize=8, color='#64748b', zorder=4)
            ax.text(x + 0.65, curr_y, attr, fontsize=7.8, color='#334155', zorder=4)
            curr_y -= line_spacing

    # Draw Entities
    # 1. PAPER Entity
    draw_entity(
        x=0.8, y=4.5, w=3.4, h=3.6,
        title="PAPER",
        pk_list=["paper_id: VARCHAR(64)"],
        fk_list=[],
        attr_list=[
            "title: VARCHAR(512)",
            "doi: VARCHAR(128)",
            "arxiv_id: VARCHAR(64)",
            "openalex_id: VARCHAR(128)",
            "publication_year: INT",
            "source: VARCHAR(32)",
            "pdf_path: VARCHAR(512)",
            "processing_status: VARCHAR(32)",
            "created_at: TIMESTAMP"
        ],
        header_color="#1d4ed8", border_color="#1e40af"
    )

    # 2. SECTION Entity
    draw_entity(
        x=5.3, y=5.2, w=3.4, h=2.8,
        title="SECTION",
        pk_list=["section_id: VARCHAR(96)"],
        fk_list=["paper_id: VARCHAR(64)"],
        attr_list=[
            "section_name: VARCHAR(256)",
            "section_order: INT",
            "section_level: INT",
            "char_count: INT"
        ],
        header_color="#059669", border_color="#047857"
    )

    # 3. CHUNK Entity
    draw_entity(
        x=9.8, y=4.5, w=3.4, h=3.5,
        title="CHUNK",
        pk_list=["chunk_id: VARCHAR(128)"],
        fk_list=["paper_id: VARCHAR(64)", "section_id: VARCHAR(96)"],
        attr_list=[
            "chunk_number: INT",
            "chunk_text: TEXT",
            "token_count: INT",
            "section_name: VARCHAR(256)",
            "hash_sha256: CHAR(64)"
        ],
        header_color="#7c3aed", border_color="#6d28d9"
    )

    # 4. EXTRACTION Entity
    draw_entity(
        x=0.8, y=0.5, w=3.4, h=3.3,
        title="EXTRACTION_RECORD",
        pk_list=["extraction_id: VARCHAR(96)"],
        fk_list=["paper_id: VARCHAR(64)"],
        attr_list=[
            "methods_json: JSON",
            "datasets_json: JSON",
            "findings_json: JSON",
            "limitations_json: JSON",
            "failure_cases_json: JSON",
            "extraction_model: VARCHAR(64)"
        ],
        header_color="#c026d3", border_color="#a21caf"
    )

    # 5. CITATION Entity (Many-to-Many associative table)
    draw_entity(
        x=5.3, y=1.2, w=3.4, h=2.6,
        title="CITATION_REFERENCE",
        pk_list=["citation_id: VARCHAR(96)"],
        fk_list=["source_paper_id: VARCHAR(64)", "target_paper_id: VARCHAR(64)"],
        attr_list=[
            "raw_citation_text: TEXT",
            "citation_context: TEXT",
            "confidence_score: FLOAT",
            "cited_year: INT"
        ],
        header_color="#d97706", border_color="#b45309"
    )

    # 6. VECTOR_POINT (Qdrant Point)
    draw_entity(
        x=9.8, y=0.5, w=3.4, h=3.2,
        title="QDRANT_VECTOR_POINT",
        pk_list=["point_id: UUIDv5 (Deterministic)"],
        fk_list=["chunk_id: VARCHAR(128)"],
        attr_list=[
            "dense_vector: FLOAT[1024]",
            "collection: 'researchmind_papers'",
            "distance_metric: 'Cosine'",
            "hnsw_m: INT (16)",
            "payload_json: JSON"
        ],
        header_color="#ea580c", border_color="#c2410c"
    )

    # Relationship connectors with Cardinalities & Verb Labels
    def draw_rel(x1, y1, x2, y2, label, card1, card2, col="#334155", rad=0.0):
        con = patches.ConnectionPatch(
            xyA=(x2, y2), xyB=(x1, y1), coordsA="data", coordsB="data",
            arrowstyle="-|>", mutation_scale=14, lw=1.6, color=col,
            connectionstyle=f"arc3,rad={rad}", zorder=1
        )
        ax.add_patch(con)
        
        # Position label in center
        mid_x = (x1 + x2) / 2
        mid_y = (y1 + y2) / 2
        ax.text(mid_x, mid_y + 0.16, label, ha='center', va='bottom',
                fontsize=7.8, fontweight='bold', color=col,
                bbox=dict(boxstyle="round,pad=0.2", facecolor='#ffffff', edgecolor=col, lw=0.8, alpha=0.95), zorder=5)
        
        # Cardinalities
        ax.text(x1 + (0.18 if x2 > x1 else -0.18), y1 + 0.12, card1,
                fontsize=8, fontweight='bold', color='#0f172a', zorder=5)
        ax.text(x2 + (-0.22 if x2 > x1 else 0.22), y2 + 0.12, card2,
                fontsize=8, fontweight='bold', color='#0f172a', zorder=5)

    # Connectors:
    # PAPER (1) ---> (1..N) SECTION
    draw_rel(4.2, 6.3, 5.3, 6.3, "HAS_SECTION", "1", "1..N", col="#047857")
    
    # SECTION (1) ---> (1..N) CHUNK
    draw_rel(8.7, 6.3, 9.8, 6.3, "HAS_CHUNK", "1", "1..N", col="#6d28d9")

    # PAPER (1) ---> (1..N) CHUNK (Direct Belongs To)
    ax.annotate('', xy=(9.8, 7.3), xytext=(4.2, 7.3),
                arrowprops=dict(arrowstyle="->", color="#1e40af", lw=1.4, linestyle="--", shrinkA=4, shrinkB=4))
    ax.text(7.0, 7.45, "DIRECT_OWNERSHIP [1 : 1..N]", ha='center', fontsize=7.5,
            fontweight='semibold', color="#1e40af", bbox=dict(boxstyle="round,pad=0.15", facecolor='#ffffff', edgecolor='#1e40af', lw=0.6))

    # PAPER (1) ---> (1..1) EXTRACTION
    draw_rel(2.5, 4.5, 2.5, 3.8, "PRODUCES_EXTRACTION", "1", "0..1", col="#a21caf")

    # CHUNK (1) ---> (1..1) VECTOR POINT
    draw_rel(11.5, 4.5, 11.5, 3.7, "EMBEDDED_AS", "1", "1..1", col="#c2410c")

    # PAPER (1) ---> (0..N) CITATION (Source)
    draw_rel(3.8, 4.5, 5.3, 3.0, "CITES_OUT", "1", "0..N", col="#b45309", rad=-0.1)

    # CITATION (0..N) ---> (1) PAPER (Target)
    draw_rel(5.3, 2.2, 4.2, 4.8, "CITED_IN", "0..N", "1", col="#b45309", rad=-0.15)

    # Legend / Key in bottom center
    legend_box = FancyBboxPatch((4.8, 0.45), 4.4, 0.65, boxstyle="round,pad=0.08",
                               facecolor='#f8fafc', edgecolor='#cbd5e1', lw=1.0)
    ax.add_patch(legend_box)
    ax.text(5.0, 0.82, "E-R Legend:", fontsize=7.5, fontweight='bold', color='#1e293b')
    ax.text(5.9, 0.82, "[PK] Primary Key", fontsize=7.2, fontweight='bold', color='#b91c1c')
    ax.text(7.2, 0.82, "[FK] Foreign Key", fontsize=7.2, fontweight='bold', color='#2563eb')
    ax.text(5.0, 0.58, "Solid: Direct Foreign Key Ref   |   Dashed: Transitive Derivation", fontsize=7.0, color='#475569')

    ax.set_xlim(0, 14.0)
    ax.set_ylim(0, 9.6)
    ax.axis('off')
    plt.tight_layout()
    output_path = os.path.join(OUTPUT_DIR, "fig3_10_database_er_diagram_detailed.png")
    fig.savefig(output_path, bbox_inches='tight', dpi=300)
    plt.close()
    print(f"Generated: {output_path}")


# ---------------------------------------------------------------------------
# 2. Dedicated Neo4j Graph Topological Schema Diagram (LPG Model)
# ---------------------------------------------------------------------------
def generate_neo4j_topological_schema():
    fig, ax = plt.subplots(figsize=(14, 9.5), dpi=300)
    ax.set_facecolor('#ffffff')
    fig.patch.set_facecolor('#ffffff')

    # Title & Subtitle Banner
    ax.text(7.0, 9.0, "ResearchMind: Neo4j Graph Topological Schema & Vector Bridge",
            ha='center', va='center', fontsize=15, fontweight='bold', color='#0f172a')
    ax.text(7.0, 8.65, "Labeled Property Graph (LPG) Topology, Node Schemas, Directed Edges, and Dual-Store Indexing",
            ha='center', va='center', fontsize=9.5, fontstyle='italic', color='#475569')

    # Helper function to draw Neo4j Node Circles with attached Property Cards
    def draw_graph_node(cx, cy, r, label, props_list, node_color, edge_color, text_color):
        # Circular Node
        circle = plt.Circle((cx, cy), r, facecolor=node_color, edgecolor=edge_color, lw=2.2, zorder=4)
        ax.add_patch(circle)
        ax.text(cx, cy, label, ha='center', va='center', fontsize=9.5, fontweight='bold', color=text_color, zorder=5)

        # Property Card below or beside
        box_w = 2.9
        box_h = 0.35 + len(props_list) * 0.22
        bx = cx - box_w / 2
        by = cy - r - box_h - 0.15
        
        pcard = FancyBboxPatch((bx, by), box_w, box_h, boxstyle="round,pad=0.06",
                               facecolor='#f8fafc', edgecolor=edge_color, lw=1.2, zorder=3)
        ax.add_patch(pcard)
        ax.text(cx, by + box_h - 0.18, f"{label} Properties", ha='center', fontsize=7.5,
                fontweight='bold', color=edge_color, zorder=4)
        
        py = by + box_h - 0.40
        for p in props_list:
            ax.text(bx + 0.12, py, f"• {p}", fontsize=7.2, color='#1e293b', zorder=4)
            py -= 0.22

        # Pin line from circle to card
        ax.plot([cx, cx], [cy - r, by + box_h], color=edge_color, lw=1.2, linestyle=':', zorder=2)

    # 1. Paper Node (:Paper)
    draw_graph_node(
        cx=2.2, cy=6.2, r=0.9,
        label="(:Paper)",
        props_list=[
            "id: String (Unique)",
            "title: String",
            "doi: String",
            "publication_year: Int",
            "arxiv_id: String",
            "openalex_id: String",
            "status: 'processed'"
        ],
        node_color="#fef3c7", edge_color="#d97706", text_color="#92400e"
    )

    # 2. Section Node (:Section)
    draw_graph_node(
        cx=7.0, cy=6.2, r=0.9,
        label="(:Section)",
        props_list=[
            "id: String (Unique)",
            "name: String",
            "level: Int",
            "section_order: Int",
            "document_id: String"
        ],
        node_color="#dbeafe", edge_color="#2563eb", text_color="#1e40af"
    )

    # 3. Chunk Node (:Chunk)
    draw_graph_node(
        cx=11.8, cy=6.2, r=0.9,
        label="(:Chunk)",
        props_list=[
            "id: String (Unique)",
            "chunk_number: Int",
            "text: String (Canonical)",
            "document_id: String",
            "section_name: String"
        ],
        node_color="#dcfce7", edge_color="#16a34a", text_color="#166534"
    )

    # 4. Method Node (:Method)
    draw_graph_node(
        cx=4.5, cy=2.2, r=0.8,
        label="(:Method)",
        props_list=[
            "name: String (Canonical)",
            "details: String",
            "architecture_type: String"
        ],
        node_color="#f3e8ff", edge_color="#9333ea", text_color="#6b21a8"
    )

    # 5. Dataset Node (:Dataset)
    draw_graph_node(
        cx=9.5, cy=2.2, r=0.8,
        label="(:Dataset)",
        props_list=[
            "name: String (Canonical)",
            "sample_size: String",
            "split: 'train/test/val'",
            "benchmark_url: String"
        ],
        node_color="#ffe4e6", edge_color="#e11d48", text_color="#9f1239"
    )

    # Dual-Store Vector Bridge (Qdrant Point Node)
    q_x, q_y, q_w, q_h = 10.1, 0.4, 3.4, 1.8
    q_box = FancyBboxPatch((q_x, q_y), q_w, q_h, boxstyle="round,pad=0.08",
                           facecolor="#fff7ed", edgecolor="#ea580c", lw=1.8, linestyle="--", zorder=3)
    ax.add_patch(q_box)
    ax.text(q_x + q_w / 2, q_y + q_h - 0.25, "Qdrant Vector Database", ha='center',
            fontsize=8.5, fontweight='bold', color="#c2410c", zorder=4)
    ax.text(q_x + q_w / 2, q_y + q_h - 0.52, "Collection: 'researchmind_papers'", ha='center',
            fontsize=7.5, fontweight='semibold', color="#9a3412", zorder=4)
    ax.text(q_x + 0.15, q_y + 0.70, "• point_id: Deterministic UUIDv5\n• vector: Float[1024] (BGE-M3)\n• payload: {chunk_id, doc_id, text}",
            fontsize=7.0, color="#7c2d12", zorder=4)

    # Relationships between Nodes
    def draw_edge(x1, y1, x2, y2, rel_type, col="#334155", rad=0.0, props=""):
        con = patches.ConnectionPatch(
            xyA=(x2, y2), xyB=(x1, y1), coordsA="data", coordsB="data",
            arrowstyle="-|>", mutation_scale=16, lw=1.8, color=col,
            connectionstyle=f"arc3,rad={rad}", zorder=3
        )
        ax.add_patch(con)
        mid_x = (x1 + x2) / 2
        mid_y = (y1 + y2) / 2
        text_disp = f"[:{rel_type}]"
        if props:
            text_disp += f"\n{{{props}}}"
        ax.text(mid_x, mid_y + (0.16 if rad >= 0 else -0.16), text_disp, ha='center', va='center',
                fontsize=7.5, fontweight='bold', color=col,
                bbox=dict(boxstyle="round,pad=0.2", facecolor='#ffffff', edgecolor=col, lw=0.9, alpha=0.95), zorder=5)

    # 1. (Paper)-[:HAS_SECTION]->(Section)
    draw_edge(3.1, 6.2, 6.1, 6.2, "HAS_SECTION", col="#d97706", props="order: Int")

    # 2. (Section)-[:HAS_CHUNK]->(Chunk)
    draw_edge(7.9, 6.2, 10.9, 6.2, "HAS_CHUNK", col="#2563eb", props="index: Int")

    # 3. (Chunk)-[:BELONGS_TO]->(Paper) [Inverse shortcut for sub-graph traversal]
    draw_edge(11.8, 7.1, 2.2, 7.1, "BELONGS_TO", col="#16a34a", rad=-0.22, props="doc_id")

    # 4. (Chunk)-[:NEXT_CHUNK]->(Chunk) [Sequential text flow]
    next_patch = patches.FancyArrowPatch(
        (12.3, 7.0), (12.7, 6.4),
        connectionstyle="arc3,rad=-1.8", arrowstyle="-|>", mutation_scale=14, lw=1.6, color="#059669", zorder=4
    )
    ax.add_patch(next_patch)
    ax.text(13.4, 6.7, "[:NEXT_CHUNK]", fontsize=7.2, fontweight='bold', color="#059669", zorder=5)

    # 5. (Paper)-[:CITES]->(Paper) [Citation network self-loop]
    cites_patch = patches.FancyArrowPatch(
        (1.8, 7.0), (1.4, 6.3),
        connectionstyle="arc3,rad=-1.8", arrowstyle="-|>", mutation_scale=14, lw=1.6, color="#b45309", zorder=4
    )
    ax.add_patch(cites_patch)
    ax.text(0.3, 6.7, "[:CITES]\n{year, ctx}", fontsize=7.2, fontweight='bold', color="#b45309", zorder=5)

    # 6. (Chunk)-[:PROPOSES_METHOD]->(Method)
    draw_edge(11.2, 5.5, 5.2, 2.5, "PROPOSES_METHOD", col="#9333ea", rad=0.08)

    # 7. (Chunk)-[:EVALUATES_ON]->(Dataset)
    draw_edge(11.5, 5.3, 9.8, 2.9, "EVALUATES_ON", col="#e11d48", rad=0.05)

    # 8. (Paper)-[:COVERS_DATASET]->(Dataset)
    draw_edge(2.8, 5.4, 8.8, 2.4, "COVERS_DATASET", col="#be123c", rad=-0.12)

    # 9. Dual-Store Bridge connector
    con_bridge = patches.ConnectionPatch(
        xyA=(11.8, 2.2), xyB=(11.8, 3.4), coordsA="data", coordsB="data",
        arrowstyle="<|-|>", mutation_scale=14, lw=1.8, color="#ea580c", linestyle="--", zorder=3
    )
    ax.add_patch(con_bridge)
    ax.text(11.8, 2.8, "Dual-Store Index Link\n(1:1 UUIDv5 Point-to-Chunk Mapping)", ha='center', va='center',
            fontsize=7.2, fontweight='bold', color="#ea580c",
            bbox=dict(boxstyle="round,pad=0.2", facecolor='#ffffff', edgecolor='#ea580c', lw=0.9), zorder=5)

    # Topological Rules Banner in bottom left
    rules_box = FancyBboxPatch((0.5, 0.4), 6.5, 1.8, boxstyle="round,pad=0.08",
                               facecolor='#f8fafc', edgecolor='#cbd5e1', lw=1.0)
    ax.add_patch(rules_box)
    ax.text(0.7, 1.95, "Topological Graph Invariants & Traversal Rules:", fontsize=8, fontweight='bold', color='#1e293b')
    ax.text(0.7, 1.65, "1. Hierarchical Hierarchy: (Paper) → (Section) → (Chunk) preserves document outline tree.", fontsize=7.0, color='#334155')
    ax.text(0.7, 1.38, "2. Sequential Continuity: (Chunk)-[:NEXT_CHUNK]->(Chunk) allows window expansion during RAG.", fontsize=7.0, color='#334155')
    ax.text(0.7, 1.11, "3. Semantic Multi-Hop: (Chunk) connects to extracted (:Method) and (:Dataset) entities.", fontsize=7.0, color='#334155')
    ax.text(0.7, 0.84, "4. Citation DAG: (Paper)-[:CITES]->(Paper) enables bibliographic coupling and co-citation.", fontsize=7.0, color='#334155')
    ax.text(0.7, 0.57, "5. Hybrid Search: Vector hit in Qdrant expands across Neo4j graph context before LLM prompt.", fontsize=7.0, color='#334155')

    ax.set_xlim(0, 14.0)
    ax.set_ylim(0, 9.6)
    ax.axis('off')
    plt.tight_layout()
    output_path = os.path.join(OUTPUT_DIR, "fig3_11_neo4j_graph_topological_schema.png")
    fig.savefig(output_path, bbox_inches='tight', dpi=300)
    plt.close()
    print(f"Generated: {output_path}")


# ---------------------------------------------------------------------------
# 3. Unified Combined Schema: E-R + Neo4j Graph Topological View
# ---------------------------------------------------------------------------
def generate_unified_schema():
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(15, 18), dpi=300, gridspec_kw={'height_ratios': [1, 1]})
    
    # Render sub-diagrams
    # We will build them cleanly in both axes
    for ax in (ax1, ax2):
        ax.set_facecolor('#ffffff')
    fig.patch.set_facecolor('#ffffff')

    # Panel A: Entity-Relationship Diagram
    ax1.text(7.5, 9.6, "(A) Database Entity-Relationship (E-R) Relational & Vector Schema",
             ha='center', va='center', fontsize=14, fontweight='bold', color='#0f172a')
    ax1.text(7.5, 9.25, "Relational Entities, Foreign Key Constraints, and 1:1 Vector Point Mapping",
             ha='center', va='center', fontsize=9.0, fontstyle='italic', color='#475569')

    # Draw ER entities in ax1
    def draw_er_box(ax, x, y, w, h, title, pks, fks, attrs, hcol, bcol):
        card = FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.06", facecolor='#ffffff', edgecolor=bcol, lw=1.6, zorder=2)
        ax.add_patch(card)
        hh = 0.50
        hdr = FancyBboxPatch((x, y + h - hh), w, hh, boxstyle="round,pad=0.06", facecolor=hcol, edgecolor=bcol, lw=1.6, zorder=3)
        ax.add_patch(hdr)
        ax.text(x + w/2, y + h - hh/2, title, ha='center', va='center', fontsize=9, fontweight='bold', color='#ffffff', zorder=4)
        cy = y + h - hh - 0.20
        ls = 0.20
        for pk in pks:
            ax.text(x + 0.12, cy, "[PK]", fontsize=7, fontweight='bold', color='#b91c1c', zorder=4)
            ax.text(x + 0.55, cy, pk, fontsize=7.5, fontweight='bold', color='#0f172a', zorder=4)
            cy -= ls
        for fk in fks:
            ax.text(x + 0.12, cy, "[FK]", fontsize=7, fontweight='bold', color='#2563eb', zorder=4)
            ax.text(x + 0.55, cy, fk, fontsize=7.5, fontweight='semibold', color='#1e293b', zorder=4)
            cy -= ls
        for a in attrs:
            ax.text(x + 0.20, cy, "•", fontsize=7.5, color='#64748b', zorder=4)
            ax.text(x + 0.55, cy, a, fontsize=7.2, color='#334155', zorder=4)
            cy -= ls

    # Entities in ax1
    draw_er_box(ax1, 0.6, 4.6, 3.4, 3.8, "PAPER (Metadata)",
                ["paper_id: VARCHAR(64)"], [],
                ["title: VARCHAR(512)", "doi: VARCHAR(128)", "arxiv_id: VARCHAR(64)", "openalex_id: VARCHAR(128)",
                 "publication_year: INT", "source: VARCHAR(32)", "pdf_path: VARCHAR(512)", "status: VARCHAR(32)"],
                "#1d4ed8", "#1e40af")

    draw_er_box(ax1, 5.8, 5.5, 3.4, 2.9, "SECTION (Outline)",
                ["section_id: VARCHAR(96)"], ["paper_id: VARCHAR(64)"],
                ["section_name: VARCHAR(256)", "section_order: INT", "section_level: INT", "char_count: INT"],
                "#059669", "#047857")

    draw_er_box(ax1, 11.0, 4.6, 3.4, 3.8, "CHUNK (Passage)",
                ["chunk_id: VARCHAR(128)"], ["paper_id: VARCHAR(64)", "section_id: VARCHAR(96)"],
                ["chunk_number: INT", "chunk_text: TEXT", "token_count: INT", "section_name: VARCHAR(256)", "hash_sha256: CHAR(64)"],
                "#7c3aed", "#6d28d9")

    draw_er_box(ax1, 0.6, 0.6, 3.4, 3.2, "EXTRACTION_RECORD",
                ["extraction_id: VARCHAR(96)"], ["paper_id: VARCHAR(64)"],
                ["methods_json: JSON", "datasets_json: JSON", "findings_json: JSON", "limitations_json: JSON", "model: VARCHAR(64)"],
                "#c026d3", "#a21caf")

    draw_er_box(ax1, 5.8, 1.2, 3.4, 2.8, "CITATION_LINK",
                ["citation_id: VARCHAR(96)"], ["source_paper_id: VARCHAR(64)", "target_paper_id: VARCHAR(64)"],
                ["citation_context: TEXT", "confidence_score: FLOAT", "cited_year: INT"],
                "#d97706", "#b45309")

    draw_er_box(ax1, 11.0, 0.6, 3.4, 3.2, "QDRANT_VECTOR_POINT",
                ["point_id: UUIDv5"], ["chunk_id: VARCHAR(128)"],
                ["dense_vector: FLOAT[1024]", "collection: 'researchmind_papers'", "distance: 'Cosine'", "payload: JSON"],
                "#ea580c", "#c2410c")

    # Connectors for ax1
    def connect_er(ax, x1, y1, x2, y2, lbl, c1, c2, col):
        con = patches.ConnectionPatch(xyA=(x2, y2), xyB=(x1, y1), coordsA="data", coordsB="data",
                                      arrowstyle="-|>", mutation_scale=13, lw=1.5, color=col, zorder=2)
        ax.add_patch(con)
        mx, my = (x1 + x2) / 2, (y1 + y2) / 2
        ax.text(mx, my + 0.15, lbl, ha='center', fontsize=7.2, fontweight='bold', color=col,
                bbox=dict(boxstyle="round,pad=0.15", facecolor='#ffffff', edgecolor=col, lw=0.7), zorder=5)
        ax.text(x1 + (0.15 if x2 > x1 else -0.15), y1 + 0.1, c1, fontsize=7.5, fontweight='bold', zorder=5)
        ax.text(x2 + (-0.20 if x2 > x1 else 0.20), y2 + 0.1, c2, fontsize=7.5, fontweight='bold', zorder=5)

    connect_er(ax1, 4.0, 6.7, 5.8, 6.7, "HAS_SECTION", "1", "1..N", "#047857")
    connect_er(ax1, 9.2, 6.7, 11.0, 6.7, "HAS_CHUNK", "1", "1..N", "#6d28d9")
    connect_er(ax1, 2.3, 4.6, 2.3, 3.8, "EXTRACTED_TO", "1", "0..1", "#a21caf")
    connect_er(ax1, 12.7, 4.6, 12.7, 3.8, "VECTOR_INDEX", "1", "1..1", "#c2410c")
    connect_er(ax1, 4.0, 5.0, 5.8, 2.8, "CITES (Out)", "1", "0..N", "#b45309")
    connect_er(ax1, 5.8, 2.0, 4.0, 4.7, "CITED_BY", "0..N", "1", "#b45309")

    ax1.set_xlim(0, 15.0)
    ax1.set_ylim(0, 10.0)
    ax1.axis('off')

    # Panel B: Neo4j Topological Graph Schema
    ax2.text(7.5, 9.6, "(B) Neo4j Graph Topological Schema & Dual-Store GraphRAG Bridge",
             ha='center', va='center', fontsize=14, fontweight='bold', color='#0f172a')
    ax2.text(7.5, 9.25, "Labeled Property Graph (LPG) Multi-Hop Navigation, Semantic Entities, and Vector Linkage",
             ha='center', va='center', fontsize=9.0, fontstyle='italic', color='#475569')

    # Helper for graph nodes in ax2
    def draw_lpg_node(ax, cx, cy, r, label, props, ncol, ecol, tcol):
        circ = plt.Circle((cx, cy), r, facecolor=ncol, edgecolor=ecol, lw=2.0, zorder=4)
        ax.add_patch(circ)
        ax.text(cx, cy, label, ha='center', va='center', fontsize=9, fontweight='bold', color=tcol, zorder=5)
        
        bw = 2.8
        bh = 0.30 + len(props) * 0.20
        bx = cx - bw / 2
        by = cy - r - bh - 0.12
        card = FancyBboxPatch((bx, by), bw, bh, boxstyle="round,pad=0.06", facecolor='#f8fafc', edgecolor=ecol, lw=1.1, zorder=3)
        ax.add_patch(card)
        ax.text(cx, by + bh - 0.15, f"{label} Properties", ha='center', fontsize=7.2, fontweight='bold', color=ecol, zorder=4)
        py = by + bh - 0.35
        for p in props:
            ax.text(bx + 0.10, py, f"• {p}", fontsize=7.0, color='#1e293b', zorder=4)
            py -= 0.20
        ax.plot([cx, cx], [cy - r, by + bh], color=ecol, lw=1.1, linestyle=':', zorder=2)

    draw_lpg_node(ax2, 2.5, 6.2, 0.85, "(:Paper)",
                  ["id: String (PK)", "title: String", "doi: String", "year: Int", "source: String"],
                  "#fef3c7", "#d97706", "#92400e")

    draw_lpg_node(ax2, 7.5, 6.2, 0.85, "(:Section)",
                  ["id: String (PK)", "name: String", "level: Int", "order: Int"],
                  "#dbeafe", "#2563eb", "#1e40af")

    draw_lpg_node(ax2, 12.5, 6.2, 0.85, "(:Chunk)",
                  ["id: String (PK)", "number: Int", "text: String", "document_id: String"],
                  "#dcfce7", "#16a34a", "#166534")

    draw_lpg_node(ax2, 5.0, 2.0, 0.75, "(:Method)",
                  ["name: String (Canonical)", "details: String", "parameters: List"],
                  "#f3e8ff", "#9333ea", "#6b21a8")

    draw_lpg_node(ax2, 10.0, 2.0, 0.75, "(:Dataset)",
                  ["name: String (Canonical)", "sample_size: String", "split: String"],
                  "#ffe4e6", "#e11d48", "#9f1239")

    # Qdrant box in ax2
    q_b = FancyBboxPatch((11.2, 0.5), 3.4, 1.6, boxstyle="round,pad=0.06",
                         facecolor="#fff7ed", edgecolor="#ea580c", lw=1.6, linestyle="--", zorder=3)
    ax2.add_patch(q_b)
    ax2.text(12.9, 1.85, "Qdrant Vector DB", ha='center', fontsize=8, fontweight='bold', color="#c2410c", zorder=4)
    ax2.text(12.9, 1.60, "'researchmind_papers'", ha='center', fontsize=7.2, color="#9a3412", zorder=4)
    ax2.text(11.4, 0.90, "• point_id: UUIDv5 (1:1 with chunk_id)\n• vector: Float[1024] (BGE-M3)\n• HNSW Cosine Metric",
             fontsize=6.8, color="#7c2d12", zorder=4)

    # Directed Edges in ax2
    def edge_lpg(ax, x1, y1, x2, y2, name, col, rad=0.0):
        con = patches.ConnectionPatch(xyA=(x2, y2), xyB=(x1, y1), coordsA="data", coordsB="data",
                                      arrowstyle="-|>", mutation_scale=14, lw=1.6, color=col, connectionstyle=f"arc3,rad={rad}", zorder=3)
        ax.add_patch(con)
        mx, my = (x1 + x2) / 2, (y1 + y2) / 2
        ax.text(mx, my + 0.16, f"[:{name}]", ha='center', va='center', fontsize=7.2, fontweight='bold', color=col,
                bbox=dict(boxstyle="round,pad=0.15", facecolor='#ffffff', edgecolor=col, lw=0.7), zorder=5)

    edge_lpg(ax2, 3.35, 6.2, 6.65, 6.2, "HAS_SECTION", "#d97706")
    edge_lpg(ax2, 8.35, 6.2, 11.65, 6.2, "HAS_CHUNK", "#2563eb")
    edge_lpg(ax2, 12.5, 7.1, 2.5, 7.1, "BELONGS_TO", "#16a34a", rad=-0.22)
    edge_lpg(ax2, 12.0, 5.5, 5.6, 2.3, "PROPOSES_METHOD", "#9333ea", rad=0.08)
    edge_lpg(ax2, 12.2, 5.4, 10.3, 2.7, "EVALUATES_ON", "#e11d48", rad=0.05)

    # Self-loops for CITES and NEXT_CHUNK
    ax2.add_patch(patches.FancyArrowPatch((2.1, 7.0), (1.7, 6.3), connectionstyle="arc3,rad=-1.8",
                                          arrowstyle="-|>", mutation_scale=13, lw=1.5, color="#b45309", zorder=4))
    ax2.text(0.7, 6.7, "[:CITES]", fontsize=7.2, fontweight='bold', color="#b45309", zorder=5)

    ax2.add_patch(patches.FancyArrowPatch((12.9, 7.0), (13.3, 6.4), connectionstyle="arc3,rad=-1.8",
                                          arrowstyle="-|>", mutation_scale=13, lw=1.5, color="#059669", zorder=4))
    ax2.text(14.0, 6.7, "[:NEXT_CHUNK]", fontsize=7.2, fontweight='bold', color="#059669", zorder=5)

    # Bridge arrow in ax2
    ax2.add_patch(patches.ConnectionPatch(xyA=(12.5, 2.1), xyB=(12.5, 3.5), coordsA="data", coordsB="data",
                                          arrowstyle="<|-|>", mutation_scale=13, lw=1.6, color="#ea580c", linestyle="--", zorder=3))
    ax2.text(12.5, 2.8, "1:1 Vector-to-Node Link", ha='center', va='center', fontsize=7.0, fontweight='bold', color="#ea580c",
             bbox=dict(boxstyle="round,pad=0.15", facecolor='#ffffff', edgecolor='#ea580c', lw=0.7), zorder=5)

    ax2.set_xlim(0, 15.0)
    ax2.set_ylim(0, 10.0)
    ax2.axis('off')

    plt.tight_layout()
    output_path = os.path.join(OUTPUT_DIR, "fig3_10_database_er_and_neo4j_graph_schema_unified.png")
    fig.savefig(output_path, bbox_inches='tight', dpi=300)
    plt.close()
    print(f"Generated: {output_path}")

if __name__ == "__main__":
    generate_er_diagram()
    generate_neo4j_topological_schema()
    generate_unified_schema()
