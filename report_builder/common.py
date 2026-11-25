import os
from docx import Document
from docx.shared import Inches, Pt, Cm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_ALIGN_VERTICAL
from docx.oxml.ns import qn, nsdecls
from docx.oxml import OxmlElement, parse_xml

ASSETS_DIR = "/home/navdeep_2302618/ResearchMind/ResearchMind/report_assets"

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

def add_chapter_title(doc, chapter_num, title_text):
    doc.add_page_break()
    p = doc.add_paragraph()
    set_para_format(p, align=WD_ALIGN_PARAGRAPH.CENTER, line_spacing=1.5, space_before=24, space_after=18, keep_with_next=True)
    run1 = p.add_run(f"CHAPTER {chapter_num}\n")
    set_run_font(run1, size=14, bold=True)
    run2 = p.add_run(title_text.upper())
    set_run_font(run2, size=14, bold=True)
    return p

def add_prelim_heading(doc, title_text):
    doc.add_page_break()
    p = doc.add_paragraph()
    set_para_format(p, align=WD_ALIGN_PARAGRAPH.CENTER, line_spacing=1.5, space_before=24, space_after=18, keep_with_next=True)
    run = p.add_run(title_text.upper())
    set_run_font(run, size=14, bold=True)
    return p

def add_sec_heading(doc, text):
    p = doc.add_paragraph()
    set_para_format(p, align=WD_ALIGN_PARAGRAPH.LEFT, line_spacing=1.5, space_before=16, space_after=6, keep_with_next=True)
    run = p.add_run(text)
    set_run_font(run, size=12, bold=True)
    return p

def add_subsec_heading(doc, text):
    p = doc.add_paragraph()
    set_para_format(p, align=WD_ALIGN_PARAGRAPH.LEFT, line_spacing=1.5, space_before=12, space_after=4, keep_with_next=True)
    run = p.add_run(text)
    set_run_font(run, size=12, bold=True, italic=True)
    return p

def add_subsubsec_heading(doc, text):
    p = doc.add_paragraph()
    set_para_format(p, align=WD_ALIGN_PARAGRAPH.LEFT, line_spacing=1.5, space_before=8, space_after=2, keep_with_next=True)
    run = p.add_run(text)
    set_run_font(run, size=12, italic=True)
    return p

def add_p(doc, text):
    p = doc.add_paragraph()
    set_para_format(p, align=WD_ALIGN_PARAGRAPH.JUSTIFY, line_spacing=2.0, space_before=0, space_after=6)
    run = p.add_run(text)
    set_run_font(run, size=12)
    return p

def add_fig(doc, img_filename, caption_text, width_inches=6.0):
    img_path = os.path.join(ASSETS_DIR, img_filename)
    if os.path.exists(img_path):
        p_img = doc.add_paragraph()
        set_para_format(p_img, align=WD_ALIGN_PARAGRAPH.CENTER, line_spacing=1.0, space_before=10, space_after=4, keep_with_next=True)
        run_img = p_img.add_run()
        run_img.add_picture(img_path, width=Inches(width_inches))
        
        # Caption at BOTTOM (Rule 6)
        p_cap = doc.add_paragraph()
        set_para_format(p_cap, align=WD_ALIGN_PARAGRAPH.CENTER, line_spacing=1.0, space_before=3, space_after=12)
        run_cap = p_cap.add_run(caption_text)
        set_run_font(run_cap, size=10, bold=True)

def add_tbl(doc, caption_text, headers, rows, col_widths=None):
    # Caption at TOP (Rule 6)
    p_cap = doc.add_paragraph()
    set_para_format(p_cap, align=WD_ALIGN_PARAGRAPH.LEFT, line_spacing=1.0, space_before=12, space_after=4, keep_with_next=True)
    run_cap = p_cap.add_run(caption_text)
    set_run_font(run_cap, size=10, bold=True)
    
    table = doc.add_table(rows=len(rows) + 1, cols=len(headers))
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    
    # Table border xml
    tblPr = table._tbl.tblPr
    borders = parse_xml(
        f'<w:tblBorders {nsdecls("w")}>\n'
        f'  <w:top w:val="single" w:sz="6" w:space="0" w:color="94A3B8"/>\n'
        f'  <w:bottom w:val="single" w:sz="8" w:space="0" w:color="334155"/>\n'
        f'  <w:left w:val="none"/>\n'
        f'  <w:right w:val="none"/>\n'
        f'  <w:insideH w:val="single" w:sz="4" w:space="0" w:color="E2E8F0"/>\n'
        f'  <w:insideV w:val="none"/>\n'
        f'</w:tblBorders>'
    )
    tblPr.append(borders)
    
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
