"""Streamlit Web Application for Resume Parsing and Profile Formatting.

Provides interactive document upload, extraction review, structured timelines,
quality metrics, and instant DOCX / JSON downloads.
"""

from __future__ import annotations

import json
import tempfile
from pathlib import Path

import streamlit as st

from src.formatter import create_profile
from src.parser import parse_file

st.set_page_config(
    page_title="Resume Parser & Profile Formatter",
    page_icon="📄",
    layout="wide"
)

st.title("📄 Enterprise Resume Parser & Formatter")
st.caption("Automated document ingestion, heuristic section parsing, and standardized DOCX generation")

uploaded_file = st.file_uploader(
    "Upload Candidate Resume (PDF, DOCX, or TXT)",
    type=["pdf", "docx", "txt"],
    help="Files are processed securely in temporary sandbox memory."
)

if uploaded_file:
    with tempfile.TemporaryDirectory() as tmp_dir:
        temp_input = Path(tmp_dir) / uploaded_file.name
        temp_input.write_bytes(uploaded_file.getvalue())

        with st.spinner("Extracting, analyzing, and validating document..."):
            try:
                parsed = parse_file(temp_input)
                temp_docx = Path(tmp_dir) / f"{temp_input.stem}_standardized.docx"
                create_profile(parsed, temp_docx)
                docx_bytes = temp_docx.read_bytes()
                json_bytes = json.dumps(parsed, indent=2).encode("utf-8")
            except Exception as exc:
                st.error(f"Processing Error: {exc}")
                st.stop()

        # Scorecard Metrics
        scorecard = parsed.get("validation", {})
        col1, col2, col3, col4 = st.columns(4)
        col1.metric("Candidate Name", parsed.get("name") or "Not Detected")
        col2.metric("Completeness Score", f"{scorecard.get('completeness_score', 0)}%")
        col3.metric("Parsing Confidence", f"{scorecard.get('confidence_score', 0)}%")
        col4.metric("Skills Detected", len(parsed.get("skills", [])))

        # Warnings / Security Flags
        if scorecard.get("security_flags"):
            for flag in scorecard["security_flags"]:
                st.warning(f"⚠️ Security Notification: {flag}")

        if scorecard.get("warnings"):
            with st.expander("Audit Warnings & Suggestions", expanded=False):
                for w in scorecard["warnings"]:
                    st.write(f"- {w}")

        # Download Buttons
        dcol1, dcol2 = st.columns(2)
        dcol1.download_button(
            label="⬇️ Download Standardized DOCX",
            data=docx_bytes,
            file_name=f"{temp_input.stem}_standardized.docx",
            mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            use_container_width=True,
        )
        dcol2.download_button(
            label="⬇️ Download Structured JSON",
            data=json_bytes,
            file_name=f"{temp_input.stem}_parsed.json",
            mime="application/json",
            use_container_width=True,
        )

        st.divider()

        # Detailed Inspection Tabs
        tab_summary, tab_exp, tab_skills, tab_edu, tab_raw = st.tabs([
            "Executive Summary",
            "Work Experience",
            "Skills Inventory",
            "Education & Projects",
            "Raw JSON Schema"
        ])

        with tab_summary:
            st.markdown(f"**Professional Title:** {parsed.get('title') or 'N/A'}")
            st.markdown(f"**Email:** {parsed.get('email') or 'N/A'} | **Phone:** {parsed.get('phone') or 'N/A'}")
            st.markdown(f"**Location:** {parsed.get('location') or 'N/A'}")
            st.markdown("### Summary Statement")
            st.write(parsed.get("sections", {}).get("summary") or "No summary detected.")

        with tab_exp:
            st.markdown("### Work History Timeline")
            structured_exp = parsed.get("structured_experience", [])
            if structured_exp:
                for exp in structured_exp:
                    st.markdown(f"#### {exp.get('role')} — *{exp.get('company')}*")
                    if exp.get("date_range"):
                        st.caption(f"🗓️ {exp.get('date_range')}")
                    for h in exp.get("highlights", []):
                        st.markdown(f"- {h}")
            else:
                st.write(parsed.get("sections", {}).get("experience") or "No experience detected.")

        with tab_skills:
            st.markdown("### Categorized Skills")
            cats = parsed.get("categorized_skills", {})
            sc1, sc2 = st.columns(2)
            with sc1:
                st.markdown("**Languages**")
                st.write(", ".join(cats.get("languages", [])) or "None")
                st.markdown("**Frameworks & Libraries**")
                st.write(", ".join(cats.get("frameworks", [])) or "None")
            with sc2:
                st.markdown("**Tools & DevOps**")
                st.write(", ".join(cats.get("tools", [])) or "None")
                st.markdown("**Cloud & Databases**")
                st.write(", ".join(cats.get("cloud_and_data", [])) or "None")

        with tab_edu:
            st.markdown("### Education")
            for edu in parsed.get("structured_education", []):
                st.markdown(f"**{edu.get('degree')}** — {edu.get('institution')} ({edu.get('year') or 'N/A'})")
            st.markdown("### Certifications")
            st.write(parsed.get("certifications") or "None detected")

        with tab_raw:
            st.json(parsed)
