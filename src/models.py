"""Domain models for the Resume Parser & Document Formatter.

Implements strongly typed, immutable dataclasses for candidate profiles,
structured work history, education, skills inventory, and audit scorecards.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any, Optional


@dataclass(frozen=True)
class ContactDetails:
    """Normalized candidate contact information."""
    name: str
    title: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    location: Optional[str] = None
    linkedin_url: Optional[str] = None
    github_url: Optional[str] = None
    portfolio_url: Optional[str] = None


@dataclass(frozen=True)
class WorkExperienceItem:
    """Structured work history record."""
    role: str
    company: str
    date_range: Optional[str] = None
    location: Optional[str] = None
    highlights: list[str] = field(default_factory=list)
    technologies: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class EducationItem:
    """Structured academic qualification record."""
    degree: str
    institution: str
    year: Optional[str] = None
    details: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class ProjectItem:
    """Notable software or analytical project record."""
    title: str
    description: str
    technologies: list[str] = field(default_factory=list)
    link: Optional[str] = None


@dataclass(frozen=True)
class SkillInventory:
    """Categorized technical and professional skills inventory."""
    languages: list[str] = field(default_factory=list)
    frameworks: list[str] = field(default_factory=list)
    tools: list[str] = field(default_factory=list)
    cloud_and_data: list[str] = field(default_factory=list)
    domain_and_soft: list[str] = field(default_factory=list)
    all_skills: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class ValidationScorecard:
    """Audit scorecard measuring profile completeness, data quality, and security flags."""
    has_name: bool
    has_contact: bool
    has_experience: bool
    has_education: bool
    has_skills: bool
    completeness_score: float  # 0.0 - 100.0%
    confidence_score: float    # 0.0 - 100.0%
    warnings: list[str] = field(default_factory=list)
    security_flags: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class ParsedResume:
    """Complete parsed profile representation with rich structured entities and backward-compatibility."""
    contact: ContactDetails
    summary: str
    skills: SkillInventory
    experience: list[WorkExperienceItem]
    education: list[EducationItem]
    certifications: list[str]
    projects: list[ProjectItem]
    sections: dict[str, str]
    validation: ValidationScorecard
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        """Convert to dict with 100% backward compatibility for legacy callers while exposing rich structure."""
        return {
            # Legacy fields expected by downstream scripts:
            "name": self.contact.name,
            "title": self.contact.title or "",
            "email": self.contact.email,
            "phone": self.contact.phone,
            "location": self.contact.location,
            "skills": self.skills.all_skills,
            "sections": self.sections,
            "validation": {
                "has_name": self.validation.has_name,
                "has_contact": self.validation.has_contact,
                "has_experience": self.validation.has_experience,
                "has_education": self.validation.has_education,
                "has_skills": self.validation.has_skills,
                "completeness_score": self.validation.completeness_score,
                "confidence_score": self.validation.confidence_score,
                "warnings": self.validation.warnings,
                "security_flags": self.validation.security_flags,
            },
            # Enterprise rich fields:
            "structured_experience": [asdict(e) for e in self.experience],
            "structured_education": [asdict(ed) for ed in self.education],
            "structured_projects": [asdict(p) for p in self.projects],
            "categorized_skills": asdict(self.skills),
            "contact_details": asdict(self.contact),
            "metadata": {
                **self.metadata,
                "schema_version": "2.0.0",
                "processed_at": datetime.now(timezone.utc).isoformat(),
            },
        }
