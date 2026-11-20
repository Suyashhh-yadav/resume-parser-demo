"""Enterprise DOCX & JSON profile formatter.

Produces clean, publication-ready standardized candidate profiles with
typographical hierarchy, metadata footers, and defense against path traversal.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any, Dict

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor

from .security import SecurityGuard

logger = logging.getLogger(__name__)

# Palette
PRIMARY_COLOR = RGBColor(0x1B, 0x36, 0x5D)    # Executive Navy
SECONDARY_COLOR = RGBColor(0x4A, 0x55, 0x68)  # Slate Grey
TEXT_DARK = RGBColor(0x1A, 0x20, 0x2C)        # Off-Black


def _add_horizontal_rule(paragraph) -> None:
    """Add a subtle decorative horizontal divider line under a heading."""
    pPr = paragraph._p.get_or_add_pPr()
    pBdr = OxmlElement('w:pBdr')
    bottom = OxmlElement('w:bottom')
    bottom.set(qn('w:val'), 'single')
    bottom.set(qn('w:sz'), '6')
    bottom.set(qn('w:space'), '1')
    bottom.set(qn('w:color'), 'CBD5E0')
    pBdr.append(bottom)
    pPr.append(pBdr)


def create_profile(parsed: Dict[str, Any], output_path: str | Path) -> Path:
    """Generate a clean, standardized DOCX candidate profile from parsed data.
    
    Args:
        parsed: Dictionary representation of parsed resume.
        output_path: Target path for the output .docx file.
        
    Returns:
        Path to the generated document.
    """
    out_file = Path(output_path)
    safe_target = SecurityGuard.sanitize_output_path(out_file.parent, out_file.name)
    safe_target.parent.mkdir(parents=True, exist_ok=True)

    doc = Document()
    
    # Page setup: Standard Letter, 0.75" margins
    section = doc.sections[0]
    section.top_margin = Inches(0.7)
    section.bottom_margin = Inches(0.7)
    section.left_margin = Inches(0.75)
    section.right_margin = Inches(0.75)

    # Base typography
    normal_style = doc.styles["Normal"]
    normal_style.font.name = "Calibri"
    normal_style.font.size = Pt(10)
    normal_style.font.color.rgb = TEXT_DARK

    # 1. Candidate Header
    name_para = doc.add_paragraph()
    name_para.paragraph_format.space_before = Pt(0)
    name_para.paragraph_format.space_after = Pt(2)
    name_run = name_para.add_run(parsed.get("name") or "Candidate Profile")
    name_run.bold = True
    name_run.font.size = Pt(20)
    name_run.font.color.rgb = PRIMARY_COLOR

    title_text = parsed.get("title")
    if title_text:
        title_para = doc.add_paragraph()
        title_para.paragraph_format.space_before = Pt(0)
        title_para.paragraph_format.space_after = Pt(4)
        title_run = title_para.add_run(title_text)
        title_run.font.size = Pt(12)
        title_run.font.color.rgb = SECONDARY_COLOR
        title_run.bold = True

    # Contact line
    contact_parts = [
        parsed.get("email"),
        parsed.get("phone"),
        parsed.get("location"),
        parsed.get("contact_details", {}).get("linkedin_url"),
        parsed.get("contact_details", {}).get("github_url"),
    ]
    active_contact = [c for c in contact_parts if c]
    if active_contact:
        contact_para = doc.add_paragraph()
        contact_para.paragraph_format.space_before = Pt(0)
        contact_para.paragraph_format.space_after = Pt(12)
        contact_run = contact_para.add_run("  •  ".join(active_contact))
        contact_run.font.size = Pt(9.5)
        contact_run.font.color.rgb = SECONDARY_COLOR

    # Helper for Section Headers
    def add_section_header(title: str):
        h = doc.add_paragraph()
        h.paragraph_format.space_before = Pt(12)
        h.paragraph_format.space_after = Pt(4)
        h.paragraph_format.keep_with_next = True
        run = h.add_run(title.upper())
        run.bold = True
        run.font.size = Pt(11)
        run.font.color.rgb = PRIMARY_COLOR
        _add_horizontal_rule(h)
        return h

    # 2. Executive Summary
    summary_text = parsed.get("sections", {}).get("summary", "").strip()
    if summary_text:
        add_section_header("Executive Summary")
        p = doc.add_paragraph(summary_text)
        p.paragraph_format.space_after = Pt(6)

    # 3. Categorized Skills
    skills_data = parsed.get("categorized_skills") or {}
    all_skills = parsed.get("skills") or []
    if all_skills:
        add_section_header("Core Competencies & Technical Skills")
        if skills_data.get("languages") or skills_data.get("frameworks") or skills_data.get("tools"):
            for label, items in [
                ("Languages", skills_data.get("languages", [])),
                ("Frameworks & Libraries", skills_data.get("frameworks", [])),
                ("Tools & Platforms", skills_data.get("tools", [])),
                ("Cloud & Databases", skills_data.get("cloud_and_data", [])),
                ("Domain & Methods", skills_data.get("domain_and_soft", [])),
            ]:
                if items:
                    p = doc.add_paragraph()
                    p.paragraph_format.space_after = Pt(2)
                    r_lbl = p.add_run(f"{label}: ")
                    r_lbl.bold = True
                    r_lbl.font.size = Pt(9.5)
                    r_val = p.add_run(", ".join(items))
                    r_val.font.size = Pt(9.5)
        else:
            p = doc.add_paragraph(", ".join(all_skills))
            p.paragraph_format.space_after = Pt(6)

    # 4. Work Experience
    structured_exp = parsed.get("structured_experience") or []
    exp_text = parsed.get("sections", {}).get("experience", "").strip()
    if structured_exp:
        add_section_header("Professional Experience")
        for exp in structured_exp:
            p = doc.add_paragraph()
            p.paragraph_format.space_before = Pt(4)
            p.paragraph_format.space_after = Pt(1)
            r_role = p.add_run(exp.get("role", "Role"))
            r_role.bold = True
            r_role.font.size = Pt(10.5)
            
            comp = exp.get("company")
            dates = exp.get("date_range")
            meta_parts = [x for x in [comp, dates] if x]
            if meta_parts:
                r_meta = p.add_run(f"  |  {'  —  '.join(meta_parts)}")
                r_meta.font.color.rgb = SECONDARY_COLOR
                r_meta.italic = True
                r_meta.font.size = Pt(10)

            for highlight in exp.get("highlights", []):
                bp = doc.add_paragraph(highlight, style="List Bullet")
                bp.paragraph_format.space_after = Pt(1.5)
    elif exp_text:
        add_section_header("Professional Experience")
        for line in exp_text.splitlines():
            line = line.strip()
            if not line:
                continue
            if line.startswith(("-", "•", "*")):
                doc.add_paragraph(line.lstrip("-•* "), style="List Bullet")
            else:
                doc.add_paragraph(line)

    # 5. Education
    structured_edu = parsed.get("structured_education") or []
    edu_text = parsed.get("sections", {}).get("education", "").strip()
    if structured_edu:
        add_section_header("Education")
        for edu in structured_edu:
            p = doc.add_paragraph()
            p.paragraph_format.space_before = Pt(3)
            p.paragraph_format.space_after = Pt(1)
            r_deg = p.add_run(edu.get("degree", ""))
            r_deg.bold = True
            inst = edu.get("institution")
            yr = edu.get("year")
            parts = [x for x in [inst, yr] if x]
            if parts:
                r_inst = p.add_run(f"  |  {'  —  '.join(parts)}")
                r_inst.font.color.rgb = SECONDARY_COLOR
    elif edu_text:
        add_section_header("Education")
        for line in edu_text.splitlines():
            if line.strip():
                doc.add_paragraph(line.strip())

    # 6. Projects & Certifications
    certs = parsed.get("certifications") or parsed.get("sections", {}).get("certifications", "")
    if certs:
        add_section_header("Certifications & Accreditations")
        if isinstance(certs, list):
            for c in certs:
                doc.add_paragraph(c, style="List Bullet")
        else:
            for line in certs.splitlines():
                if line.strip():
                    doc.add_paragraph(line.strip(), style="List Bullet")

    projects = parsed.get("structured_projects") or []
    if projects:
        add_section_header("Key Projects")
        for proj in projects:
            p = doc.add_paragraph()
            p.paragraph_format.space_before = Pt(3)
            p.paragraph_format.space_after = Pt(1)
            r = p.add_run(proj.get("title", ""))
            r.bold = True
            if proj.get("description"):
                doc.add_paragraph(proj["description"])

    # Document Footer
    footer = section.footer
    footer_para = footer.paragraphs[0]
    footer_para.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    f_run = footer_para.add_run("Standardized Profile Document  •  Confidential")
    f_run.font.size = Pt(8)
    f_run.font.color.rgb = SECONDARY_COLOR

    doc.save(str(safe_target))
    return safe_target
