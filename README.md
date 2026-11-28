# Enterprise Resume Parser & Profile Formatter

[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/downloads/)
[![Architecture: Clean DDD](https://img.shields.io/badge/architecture-Clean%20DDD-green.svg)](#architecture)
[![Security Audited](https://img.shields.io/badge/security-audited-brightgreen.svg)](#security--defensive-engineering)
[![Tests: 14/14 Passed](https://img.shields.io/badge/tests-14%2F14%20passed-success.svg)](#test-suite--quality-engineering)

A modular, deterministic document-processing engine that extracts candidate data from PDF, DOCX, and TXT files using rule-based regex and section heuristics, performs defensive security sanitization, classifies technical skills taxonomically, computes profile completeness & parsing confidence scores, and formats standardized DOCX and JSON profiles.

> **Relationship to Production Work:** This repository is a **sanitized, offline regex-only demo** (`PDF/DOCX/TXT`, synthetic sample in `data/samples/sample_resume.txt`) built to demonstrate clean parsing architecture and testing without proprietary templates or API keys. The production resume-formatting pipeline built at Technoedge Learning Services Ltd used the **Gemini API** alongside `pandas`, `openpyxl`, `python-docx`, and `pdfplumber` across PDF, Word, Excel, and image formats.

---

## 🎯 Problem, Method & Verification Findings

- **Problem:** Converting inconsistent candidate/trainer resumes into standardized company profile templates took ~22 minutes manually per document (estimated baseline).
- **Method:** Rule-based section segmentation, regex extraction (email, phone, LinkedIn, GitHub, date ranges), skill taxonomy classification, and automated DOCX/JSON rendering with path-traversal and prompt-injection guards.
- **Verification:** `14/14` unit tests pass (`pytest -v`), validating contact extraction, banner filtering, date-range vs. phone disambiguation, prompt-injection detection, and DOCX generation on synthetic sample inputs.

---

## 🏛️ Architecture & System Design

The system adheres to **Clean Architecture** and **Domain-Driven Design (DDD)**, decoupling raw I/O extraction from domain models, business parsing rules, and output formatting.

```
                    ┌────────────────────────┐
                    │   Input Source Files   │
                    │   (PDF / DOCX / TXT)   │
                    └───────────┬────────────┘
                                │
                 [Security Guard: Size & Path]
                                │
                                ▼
                    ┌────────────────────────┐
                    │    Extraction Layer    │
                    │   (Txt / Docx / Pdf)   │
                    └───────────┬────────────┘
                                │ Sanitized Text
                                ▼
                    ┌────────────────────────┐
                    │     Parsing Engine     │
                    │  - Contact & Profiles  │
                    │  - Section Anti-Alias  │
                    │  - Structured Timeline │
                    │  - Skills Taxonomy     │
                    │  - Prompt Injection    │
                    └───────────┬────────────┘
                                │ ParsedResume Domain Model
                                ▼
        ┌───────────────────────┴───────────────────────┐
        ▼                                               ▼
┌─────────────────────────┐               ┌─────────────────────────┐
│     JSON Formatter      │               │     DOCX Formatter      │
│  (Structured Schema v2) │               │   (Standard Typography) │
└─────────────────────────┘               └─────────────────────────┘
```

---

## 🛡️ Security & Defensive Engineering

Designed with defensive principles expected by enterprise security teams:
1. **Denial-of-Service (DoS) Protection:** Enforces strict 15MB file size boundaries and 500,000 character limits to prevent memory exhaustion.
2. **Path Traversal Defense:** Every file export is validated via `SecurityGuard.sanitize_output_path()` to ensure writes cannot escape the intended target directory.
3. **Prompt Injection & Adversarial Document Detection:** Scans resumes for embedded LLM jailbreak sequences (`"ignore previous instructions"`, `system prompt override`, etc.) and flags them in the audit scorecard.
4. **Input Sanitization:** Strips null bytes, non-printable characters, and malformed unicode controls before regex tokenization.

---

## 🔍 Domain Models & Capabilities

- **Contact & Online Identity:** Robust extraction of candidate name, title, RFC-compliant email, international phone formats (E.164, national), LinkedIn URLs, and GitHub profiles.
- **Structured Work Experience:** Segments raw text into structured `WorkExperienceItem` records containing `role`, `company`, `date_range`, and bulleted `highlights`.
- **Structured Education:** Normalizes degree programs, universities, and graduation years.
- **Taxonomical Skill Classification:** Automatically clusters raw skills into *Languages*, *Frameworks & Libraries*, *Tools & DevOps*, and *Cloud & Databases*.
- **Audit & Validation Scorecard:** Computes quantitative `completeness_score` (0–100%) and `confidence_score` with actionable warnings for reviewers.

---

## 🧪 Test Suite & Quality Engineering

The test suite covers 14 test scenarios:
- **Legacy Compatibility:** Verifies original demo expectations remain unbroken.
- **Banner Filtering:** Ensures titles like `CURRICULUM VITAE` do not corrupt candidate names.
- **International Contacts:** Tests multi-country phone formats and profile links.
- **ReDoS & Anti-Aliasing:** Verifies date ranges like `2019-2023` are not false-positive phone numbers.
- **Security Penetration:** Tests prompt injection detection and path traversal rejection.
- **DOCX Generation:** Verifies document integrity, paragraph counts, and styling.

Run test suite:
```bash
pytest -v
```

---

## 🚀 Usage & Deployment

### 1. Command Line Interface (CLI)
```bash
# Parse sample resume and generate both JSON and standardized DOCX
python -m src.cli data/samples/sample_resume.txt --output-dir outputs

# Validate completeness without writing documents
python -m src.cli data/samples/sample_resume.txt --validate-only

# Generate JSON only
python -m src.cli data/samples/sample_resume.txt --format json --output-dir outputs
```

### 2. Interactive Web Application (Streamlit)
```bash
streamlit run app.py
```
Provides drag-and-drop document upload, real-time validation gauges, timeline inspection tabs, categorized skill pills, and instant one-click downloads.
