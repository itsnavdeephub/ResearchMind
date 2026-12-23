#!/usr/bin/env python3
"""
ResearchMind Master Major Project Report Compiler
Strictly following GNDEC CSE Guidelines:
- Document Format: docx
- Double line spacing (2.0)
- Margins: Left 3.5cm, Top 2.5cm, Right 1.25cm, Bottom 1.25cm
- Font: Times New Roman 12pt (British English)
- Captions: Figure captions at BOTTOM, Table captions at TOP
- Conclusions <= 2 pages
- Target page count: 80 - 90 pages
- Chapters 1 to 6 strictly as per GNDEC syllabus
- Fully embedded Matplotlib figures and complete academic tables
"""

import os
import sys
from docx import Document
from docx.shared import Inches, Pt, Cm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

from report_builder.front_matter import build_front_matter
from report_builder.chapter1 import build_chapter1
from report_builder.chapter2 import build_chapter2
from report_builder.chapter3 import build_chapter3
from report_builder.chapter4 import build_chapter4
from report_builder.chapter5 import build_chapter5
from report_builder.chapter6 import build_chapter6
from report_builder.references import build_references

DOCX_PATH = "/home/navdeep_2302618/ResearchMind/ResearchMind/ResearchMind_Project_Report.docx"

def compile_report():
    print("Initializing ResearchMind Master Project Report...")
    doc = Document()

    # 1. Page Margins & Setup (GNDEC Major Project Report Specifications)
    section = doc.sections[0]
    section.page_height = Cm(29.7)
    section.page_width = Cm(21.0)
    section.left_margin = Cm(3.5)
    section.right_margin = Cm(1.25)
    section.top_margin = Cm(2.5)
    section.bottom_margin = Cm(1.25)

    # 2. Centered Page Numbering in Footer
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

    # 3. Build Front Matter (Abstract, Acknowledgement, List of Figures, List of Tables, Table of Contents)
    print("Building Front Matter...")
    build_front_matter(doc)

    # 4. Build Chapter 1: Introduction (1.1 - 1.8 + Fig 1.1)
    print("Building Chapter 1: Introduction...")
    build_chapter1(doc)

    # 5. Build Chapter 2: Requirement Analysis and System Specification (2.1 - 2.3 + Tables 2.1, 2.2)
    print("Building Chapter 2: Requirement Analysis & System Specification...")
    build_chapter2(doc)

    # 6. Build Chapter 3: System Design (3.1 - 3.4 + Figs 3.1 - 3.10 + Tables 3.1 - 3.4)
    print("Building Chapter 3: System Design...")
    build_chapter3(doc)

    # 7. Build Chapter 4: Implementation and Testing (4.1 - 4.4 + Fig 4.1 + Tables 4.1 - 4.5)
    print("Building Chapter 4: Implementation and Testing...")
    build_chapter4(doc)

    # 8. Build Chapter 5: Results and Discussions (5.1 - 5.3 + Figs 5.1 - 5.7 + Tables 5.1 - 5.5)
    print("Building Chapter 5: Results and Discussions...")
    build_chapter5(doc)

    # 9. Build Chapter 6: Conclusion and Future Scope (6.1, 6.2 <= 2 pages)
    print("Building Chapter 6: Conclusion and Future Scope...")
    build_chapter6(doc)

    # 10. Build References / Bibliography (45 Citations)
    print("Building References / Bibliography...")
    build_references(doc)

    # 11. Save Document
    print(f"Saving compiled DOCX to: {DOCX_PATH}")
    doc.save(DOCX_PATH)
    print("Compilation completed successfully!")

if __name__ == "__main__":
    compile_report()
