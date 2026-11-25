#!/usr/bin/env python3
"""
ResearchMind: Major Project Report Generator
Following GNDEC CSE Format Specifications:
- Double line spacing
- Margins: Left 3.5cm, Top 2.5cm, Right 1.25cm, Bottom 1.25cm
- Times New Roman 12pt (British English)
- Captions: Figure captions at BOTTOM, Table captions at TOP
- Conclusions <= 2 pages
- Target page count: 80 - 90 pages
- Chapters 1 to 6 strictly as per GNDEC syllabus
- Includes all Figures (Matplotlib PNGs) and structured academic tables
"""

import os
import sys
from docx import Document
from docx.shared import Inches, Pt, Cm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_ALIGN_VERTICAL
from docx.oxml.ns import qn, nsdecls
from docx.oxml import OxmlElement, parse_xml

ASSETS_DIR = "/home/navdeep_2302618/ResearchMind/ResearchMind/report_assets"
DOCX_OUT = "/home/navdeep_2302618/ResearchMind/ResearchMind/ResearchMind_Project_Report.docx"

doc = Document()

# Configure A4 and exact GNDEC margins
section = doc.sections[0]
section.page_height = Cm(29.7)
section.page_width = Cm(21.0)
section.left_margin = Cm(3.5)
section.right_margin = Cm(1.25)
section.top_margin = Cm(2.5)
section.bottom_margin = Cm(1.25)

# Page number footer
footer = section.footer
footer_p = footer.paragraphs[0]
footer_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
f_run = footer_p.add_run()
fldChar1 = OxmlElement('w:fldChar')
fldChar1.set(qn('w:fldCharType'), 'begin')
instrText = OxmlElement('w:instrText')
instrText.set(qn('xml:space'), 'preserve')
instrText.text = "PAGE"
fldChar2 = OxmlElement('w:fldChar')
fldChar2.set(qn('w:fldCharType'), 'separate')
fldChar3 = OxmlElement('w:fldChar')
fldChar3.set(qn('w:fldCharType'), 'end')
f_run._r.append(fldChar1)
f_run._r.append(instrText)
f_run._r.append(fldChar2)
f_run._r.append(fldChar3)
f_run.font.name = 'Times New Roman'
f_run.font.size = Pt(11)

def set_run_font(run, size=12, bold=False, italic=False, color_rgb=(0,0,0)):
    run.font.name = 'Times New Roman'
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.italic = italic
    run.font.color.rgb = RGBColor(*color_rgb)
    rPr = run._r.get_or_add_rPr()
    rFonts = OxmlElement('w:rFonts')
    rFonts.set(qn('w:ascii'), 'Times New Roman')
    rFonts.set(qn('w:hAnsi'), 'Times New Roman')
    rFonts.set(qn('w:cs'), 'Times New Roman')
    rPr.append(rFonts)

def set_para_format(p, align=WD_ALIGN_PARAGRAPH.LEFT, line_spacing=2.0, space_before=0, space_after=6, keep_with_next=False):
    p.alignment = align
    p.paragraph_format.line_spacing = line_spacing
    p.paragraph_format.space_before = Pt(space_before)
    p.paragraph_format.space_after = Pt(space_after)
    p.paragraph_format.keep_with_next = keep_with_next

def add_chapter_heading(title_text):
    doc.add_page_break()
    p = doc.add_paragraph()
    set_para_format(p, align=WD_ALIGN_PARAGRAPH.CENTER, line_spacing=1.5, space_before=18, space_after=18, keep_with_next=True)
    run = p.add_run(title_text.upper())
    set_run_font(run, size=14, bold=True)
    return p

def add_section_heading(text):
    p = doc.add_paragraph()
    set_para_format(p, align=WD_ALIGN_PARAGRAPH.LEFT, line_spacing=1.5, space_before=14, space_after=6, keep_with_next=True)
    run = p.add_run(text)
    set_run_font(run, size=12, bold=True)
    return p

def add_subsection_heading(text):
    p = doc.add_paragraph()
    set_para_format(p, align=WD_ALIGN_PARAGRAPH.LEFT, line_spacing=1.5, space_before=10, space_after=4, keep_with_next=True)
    run = p.add_run(text)
    set_run_font(run, size=12, bold=True, italic=True)
    return p

def add_body_p(text):
    p = doc.add_paragraph()
    set_para_format(p, align=WD_ALIGN_PARAGRAPH.JUSTIFY, line_spacing=2.0, space_before=0, space_after=6)
    run = p.add_run(text)
    set_run_font(run, size=12)
    return p

def add_figure(img_filename, caption_text, width_inches=6.0):
    img_path = os.path.join(ASSETS_DIR, img_filename)
    if os.path.exists(img_path):
        p_img = doc.add_paragraph()
        set_para_format(p_img, align=WD_ALIGN_PARAGRAPH.CENTER, line_spacing=1.0, space_before=10, space_after=4, keep_with_next=True)
        run_img = p_img.add_run()
        run_img.add_picture(img_path, width=Inches(width_inches))
        
        # Caption at BOTTOM (Rule 6)
        p_cap = doc.add_paragraph()
        set_para_format(p_cap, align=WD_ALIGN_PARAGRAPH.CENTER, line_spacing=1.0, space_before=2, space_after=12)
        run_cap = p_cap.add_run(caption_text)
        set_run_font(run_cap, size=10, bold=True)

def add_table_with_caption(caption_text, headers, rows, col_widths=None):
    # Caption at TOP (Rule 6)
    p_cap = doc.add_paragraph()
    set_para_format(p_cap, align=WD_ALIGN_PARAGRAPH.LEFT, line_spacing=1.0, space_before=12, space_after=4, keep_with_next=True)
    run_cap = p_cap.add_run(caption_text)
    set_run_font(run_cap, size=10, bold=True)
    
    table = doc.add_table(rows=len(rows) + 1, cols=len(headers))
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    
    # Header Row
    hdr_cells = table.rows[0].cells
    for i, h_text in enumerate(headers):
        hdr_cells[i].text = h_text
        set_cell_background(hdr_cells[i], "F1F5F9")
        for p in hdr_cells[i].paragraphs:
            set_para_format(p, align=WD_ALIGN_PARAGRAPH.CENTER, line_spacing=1.0, space_before=4, space_after=4)
            for r in p.runs:
                set_run_font(r, size=9.5, bold=True)
                
    # Data Rows
    for r_idx, row_data in enumerate(rows):
        row_cells = table.rows[r_idx + 1].cells
        bg_col = "FFFFFF" if r_idx % 2 == 0 else "F8FAFC"
        for c_idx, cell_value in enumerate(row_data):
            row_cells[c_idx].text = str(cell_value)
            set_cell_background(row_cells[c_idx], bg_col)
            for p in row_cells[c_idx].paragraphs:
                set_para_format(p, align=WD_ALIGN_PARAGRAPH.LEFT, line_spacing=1.15, space_before=3, space_after=3)
                for r in p.runs:
                    set_run_font(r, size=9)
                    
    # Set widths if specified
    if col_widths:
        for row in table.rows:
            for idx, width in enumerate(col_widths):
                row.cells[idx].width = Inches(width)
                
    p_after = doc.add_paragraph()
    set_para_format(p_after, line_spacing=1.0, space_before=0, space_after=6)

def set_cell_background(cell, hex_color):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{hex_color}"/>')
    tcPr.append(shd)

print("Helper functions initialized.")
