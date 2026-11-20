"""Enterprise-grade Resume Parser & Information Extraction Engine.

Features:
- Robust multi-strategy candidate name & contact detection.
- Heuristic and regex anti-aliasing for section headers.
- Semantic extraction of structured Work Experience & Education timelines.
- Taxonomical skill normalization & categorization.
- Defensive prompt-injection scanning and completeness scorecard.
"""

from __future__ import annotations

import logging
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

from .extractors import extract_text
from .models import (
    ContactDetails,
    EducationItem,
    ParsedResume,
    ProjectItem,
    SkillInventory,
    ValidationScorecard,
    WorkExperienceItem,
)
from .security import SecurityGuard

logger = logging.getLogger(__name__)

# Section Aliases mapped to canonical section keys
SECTION_ALIASES: Dict[str, Set[str]] = {
    "summary": {
        "summary", "professional summary", "profile", "objective", "career objective",
        "about", "about me", "career summary", "profile summary", "executive summary", "overview"
    },
    "skills": {
        "skills", "technical skills", "core skills", "competencies", "key skills",
        "areas of expertise", "technical expertise", "skills and competencies",
        "core competencies", "technical proficiency", "proficiencies", "tech stack"
    },
    "experience": {
        "experience", "work experience", "professional experience", "employment",
        "employment history", "work history", "professional background", "career history",
        "relevant experience", "work background"
    },
    "education": {
        "education", "academic background", "educational background", "academic qualifications",
        "education and training", "academics", "qualifications", "educational qualifications"
    },
    "certifications": {
        "certifications", "certificates", "licenses", "licenses and certifications",
        "professional certifications", "accreditations", "courses and certifications"
    },
    "projects": {
        "projects", "selected projects", "personal projects", "key projects",
        "project experience", "academic projects", "technical projects", "portfolio"
    },
}

# Known banner keywords that are NOT candidate names
BANNER_KEYWORDS = {
    "curriculum vitae", "resume", "cv", "bio", "profile",
    "confidential", "biodata", "personal resume", "applicant"
}

# Standard tech taxonomy for automatic skill classification
KNOWN_TAXONOMY = {
    "languages": {
        "python", "javascript", "typescript", "java", "c++", "c#", "c", "go", "golang",
        "rust", "ruby", "php", "swift", "kotlin", "scala", "r", "sql", "bash", "shell",
        "html", "css", "html5", "css3", "sass", "graphql"
    },
    "frameworks": {
        "react", "react.js", "next.js", "vue", "vue.js", "angular", "node.js", "nodejs",
        "express", "express.js", "django", "flask", "fastapi", "spring", "spring boot",
        "asp.net", ".net core", "pytorch", "tensorflow", "keras", "scikit-learn", "pandas",
        "numpy", "tailwind", "bootstrap"
    },
    "tools": {
        "git", "github", "gitlab", "docker", "kubernetes", "k8s", "terraform", "ansible",
        "jenkins", "ci/cd", "linux", "nginx", "jira", "confluence", "excel", "power bi",
        "tableau", "figma", "postman"
    },
    "cloud_and_data": {
        "aws", "amazon web services", "azure", "gcp", "google cloud", "postgresql", "postgres",
        "mysql", "mongodb", "redis", "elasticsearch", "sqlite", "oracle", "snowflake",
        "bigquery", "kafka", "spark", "hadoop", "dynamodb"
    },
}

# Regex Patterns
EMAIL_REGEX = re.compile(r"[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+", re.IGNORECASE)
LINKEDIN_REGEX = re.compile(r"(?:https?://)?(?:www\.)?linkedin\.com/in/[a-zA-Z0-9_-]+", re.IGNORECASE)
GITHUB_REGEX = re.compile(r"(?:https?://)?(?:www\.)?github\.com/[a-zA-Z0-9_-]+", re.IGNORECASE)
PHONE_REGEX = re.compile(
    r"(?:\+?\d{1,3}[-.\s]?)?\(?\d{2,4}\)?[-.\s]?\d{3,4}[-.\s]?\d{3,4}"
)
DATE_RANGE_REGEX = re.compile(
    r"(?:(?:jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\.?\s+)?\d{4}\s*(?:-|–|—|to)\s*(?:(?:(?:jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\.?\s+)?\d{4}|present|current|now)",
    re.IGNORECASE
)


def _clean_lines(text: str) -> List[str]:
    """Clean whitespace and break into non-empty stripped lines."""
    raw = text.replace("\r\n", "\n").replace("\r", "\n")
    lines = [re.sub(r"[ \t]+", " ", line).strip() for line in raw.split("\n")]
    return [line for line in lines if line]


def _extract_contact_info(lines: List[str], full_text: str) -> ContactDetails:
    """Robustly extract candidate contact details and online profiles."""
    email_match = EMAIL_REGEX.search(full_text)
    email = email_match.group(0).lower() if email_match else None

    linkedin_match = LINKEDIN_REGEX.search(full_text)
    linkedin = linkedin_match.group(0) if linkedin_match else None

    github_match = GITHUB_REGEX.search(full_text)
    github = github_match.group(0) if github_match else None

    # Search for phone in top lines first to avoid matching dates in experience
    phone = None
    header_block = "\n".join(lines[:12]) if len(lines) >= 12 else full_text
    phone_candidates = PHONE_REGEX.findall(header_block)
    for cand in phone_candidates:
        # Avoid matching simple year spans like "2020-2024"
        digits_only = re.sub(r"\D", "", cand)
        if 8 <= len(digits_only) <= 15:
            phone = cand.strip()
            break

    # Extract Candidate Name & Title from first few non-banner lines
    name = ""
    title = ""
    candidate_lines = []
    for line in lines[:8]:
        norm = line.lower().strip()
        if norm in BANNER_KEYWORDS or any(norm.startswith(b) for b in BANNER_KEYWORDS):
            continue
        if "@" in line or (phone and phone in line):
            continue
        candidate_lines.append(line)

    if candidate_lines:
        name = candidate_lines[0]
        # Clean special chars from name
        name = re.sub(r"^[^\w]+|[^\w]+$", "", name).strip()
        if len(candidate_lines) > 1 and not any(s in candidate_lines[1].lower() for s in SECTION_ALIASES):
            title = candidate_lines[1]

    # Location heuristic (e.g. "City, State" or line with pipe)
    location = None
    for line in lines[:6]:
        if ("|" in line or "," in line) and not ("@" in line or (phone and phone in line)):
            parts = [p.strip() for p in re.split(r"[,|]", line) if p.strip()]
            for p in parts:
                if len(p) < 40 and not any(c.isdigit() for c in p) and p != name and p != title:
                    location = p
                    break

    return ContactDetails(
        name=name,
        title=title if title else None,
        email=email,
        phone=phone,
        location=location,
        linkedin_url=linkedin,
        github_url=github,
    )


def _segment_sections(lines: List[str]) -> Tuple[Dict[str, List[str]], Dict[str, str]]:
    """Segment document lines into recognized section buckets."""
    sections: Dict[str, List[str]] = {key: [] for key in SECTION_ALIASES}
    current_section: Optional[str] = None

    for line in lines:
        # Normalize line to test if it's a heading
        cleaned_heading = re.sub(r"^[#*•\s\-\d.]+", "", line).strip()
        cleaned_heading = re.sub(r"[:\s]+$", "", cleaned_heading)
        normalized = re.sub(r"[^a-z0-9 ]+", "", cleaned_heading.lower()).strip()

        matched_section = None
        if len(normalized) <= 45:
            for section_key, aliases in SECTION_ALIASES.items():
                if normalized in aliases:
                    matched_section = section_key
                    break

        if matched_section:
            current_section = matched_section
            continue

        if current_section:
            sections[current_section].append(line)

    raw_sections = {k: "\n".join(v).strip() for k, v in sections.items()}
    return sections, raw_sections


def _categorize_skills(skills_lines: List[str], full_text: str) -> SkillInventory:
    """Normalize and taxonomically classify skills into distinct professional categories."""
    raw_text = " ".join(skills_lines)
    tokens: Set[str] = set()

    # Split by delimiters
    for part in re.split(r"[,;|•\n/]", raw_text):
        cleaned = re.sub(r"^[^\w]+|[^\w]+$", "", part).strip()
        if cleaned and len(cleaned) <= 40:
            tokens.add(cleaned)

    languages: List[str] = []
    frameworks: List[str] = []
    tools: List[str] = []
    cloud_and_data: List[str] = []
    domain_and_soft: List[str] = []

    for token in sorted(tokens):
        lower = token.lower()
        if lower in KNOWN_TAXONOMY["languages"]:
            languages.append(token)
        elif lower in KNOWN_TAXONOMY["frameworks"]:
            frameworks.append(token)
        elif lower in KNOWN_TAXONOMY["tools"]:
            tools.append(token)
        elif lower in KNOWN_TAXONOMY["cloud_and_data"]:
            cloud_and_data.append(token)
        else:
            domain_and_soft.append(token)

    return SkillInventory(
        languages=languages,
        frameworks=frameworks,
        tools=tools,
        cloud_and_data=cloud_and_data,
        domain_and_soft=domain_and_soft,
        all_skills=sorted(tokens),
    )


def _extract_work_experience(exp_lines: List[str]) -> List[WorkExperienceItem]:
    """Structure work experience lines into granular job history records."""
    items: List[WorkExperienceItem] = []
    if not exp_lines:
        return items

    current_role = ""
    current_company = ""
    current_dates = None
    current_highlights: List[str] = []

    for line in exp_lines:
        date_match = DATE_RANGE_REGEX.search(line)
        # Check if line looks like a job header: e.g. "Software Engineer | Google | 2020-2023"
        if ("|" in line or " at " in line.lower() or " – " in line or " - " in line) and (date_match or len(line.split("|")) >= 2):
            if current_role or current_company:
                items.append(
                    WorkExperienceItem(
                        role=current_role or "Role",
                        company=current_company or "Company",
                        date_range=current_dates,
                        highlights=list(current_highlights),
                    )
                )
                current_highlights = []

            parts = [p.strip() for p in line.split("|") if p.strip()]
            if len(parts) >= 2:
                current_role = parts[0]
                current_company = parts[1]
                current_dates = parts[2] if len(parts) > 2 else (date_match.group(0) if date_match else None)
            else:
                current_role = line
                current_company = ""
                current_dates = date_match.group(0) if date_match else None
        elif line.startswith(("-", "•", "*", "–")):
            bullet = line.lstrip("-•*– ").strip()
            if bullet:
                current_highlights.append(bullet)
        else:
            if not current_role:
                current_role = line
            else:
                current_highlights.append(line)

    if current_role or current_company:
        items.append(
            WorkExperienceItem(
                role=current_role or "Role",
                company=current_company or "Company",
                date_range=current_dates,
                highlights=list(current_highlights),
            )
        )

    return items


def _extract_education(edu_lines: List[str]) -> List[EducationItem]:
    """Structure education lines into degree and institution records."""
    items: List[EducationItem] = []
    for line in edu_lines:
        if not line.strip():
            continue
        parts = [p.strip() for p in re.split(r"[|,•]", line) if p.strip()]
        year_match = re.search(r"\b(19\d{2}|20\d{2})\b", line)
        year = year_match.group(0) if year_match else None
        
        if len(parts) >= 2:
            items.append(
                EducationItem(
                    degree=parts[0],
                    institution=parts[1],
                    year=year,
                )
            )
        else:
            items.append(
                EducationItem(
                    degree=line,
                    institution="",
                    year=year,
                )
            )
    return items


def _evaluate_scorecard(
    contact: ContactDetails,
    sections: Dict[str, str],
    skills: SkillInventory,
    security_flags: List[str]
) -> ValidationScorecard:
    """Calculate objective completeness and parsing confidence scorecards."""
    has_name = bool(contact.name and len(contact.name.strip()) >= 2)
    has_contact = bool(contact.email or contact.phone)
    has_experience = bool(sections.get("experience", "").strip())
    has_education = bool(sections.get("education", "").strip())
    has_skills = bool(skills.all_skills or sections.get("skills", "").strip())

    # Weighted Completeness Score (0-100)
    weights = [
        (has_name, 20.0),
        (has_contact, 20.0),
        (has_experience, 25.0),
        (has_education, 20.0),
        (has_skills, 15.0),
    ]
    completeness = sum(w for passed, w in weights if passed)

    # Confidence Score based on density & consistency
    confidence = 100.0
    warnings: List[str] = []
    if not has_name:
        confidence -= 25.0
        warnings.append("Missing candidate name")
    if not has_contact:
        confidence -= 20.0
        warnings.append("Missing contact information (email/phone)")
    if not has_experience:
        confidence -= 20.0
        warnings.append("Missing work experience section")
    if not has_education:
        confidence -= 15.0
        warnings.append("Missing education section")
    if not has_skills:
        confidence -= 10.0
        warnings.append("No technical skills detected")

    return ValidationScorecard(
        has_name=has_name,
        has_contact=has_contact,
        has_experience=has_experience,
        has_education=has_education,
        has_skills=has_skills,
        completeness_score=round(completeness, 1),
        confidence_score=max(0.0, round(confidence, 1)),
        warnings=warnings,
        security_flags=security_flags,
    )


def parse_text_to_model(text: str) -> ParsedResume:
    """Parse resume text into a strongly typed, immutable ParsedResume model."""
    if not isinstance(text, str):
        raise TypeError("Resume content must be text.")

    sanitized = SecurityGuard.sanitize_text(text)
    security_flags = SecurityGuard.scan_for_prompt_injection(sanitized)
    lines = _clean_lines(sanitized)

    contact = _extract_contact_info(lines, sanitized)
    raw_list_sections, raw_sections = _segment_sections(lines)
    skills = _categorize_skills(raw_list_sections["skills"], sanitized)
    experience = _extract_work_experience(raw_list_sections["experience"])
    education = _extract_education(raw_list_sections["education"])

    projects: List[ProjectItem] = []
    for proj_line in raw_list_sections["projects"]:
        if proj_line.strip():
            projects.append(ProjectItem(title=proj_line, description="", technologies=[]))

    scorecard = _evaluate_scorecard(contact, raw_sections, skills, security_flags)

    return ParsedResume(
        contact=contact,
        summary=raw_sections.get("summary", ""),
        skills=skills,
        experience=experience,
        education=education,
        certifications=[c.strip() for c in raw_list_sections["certifications"] if c.strip()],
        projects=projects,
        sections=raw_sections,
        validation=scorecard,
        metadata={"character_count": len(sanitized), "line_count": len(lines)},
    )


def parse_text(text: str) -> dict:
    """Parse raw resume text and return a backwards-compatible dictionary representation."""
    return parse_text_to_model(text).to_dict()


def parse_file(path: str | Path) -> dict:
    """Safely extract and parse a resume file (PDF, DOCX, TXT)."""
    return parse_text(extract_text(path))
