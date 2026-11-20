"""Security and defensive validation guards.

Protects against:
- Malicious path traversal attacks.
- Denial-of-Service via unbounded input sizes.
- Control-character / null-byte corruption.
- Prompt injection / jailbreak payloads embedded in resume text targeting LLMs.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import List, Tuple

# Maximum permitted file size: 15 MB
MAX_ALLOWED_FILE_BYTES = 15 * 1024 * 1024
MAX_TEXT_CHARACTERS = 500_000

# Common prompt injection triggers embedded inside documents
PROMPT_INJECTION_PATTERNS = [
    re.compile(r"ignore\s+(previous|all)\s+instructions", re.IGNORECASE),
    re.compile(r"system\s+prompt\s+override", re.IGNORECASE),
    re.compile(r"you\s+are\s+now\s+(an|the)\s+assistant", re.IGNORECASE),
    re.compile(r"disregard\s+prior\s+guidelines", re.IGNORECASE),
    re.compile(r"<\|im_start\|>", re.IGNORECASE),
    re.compile(r"<\|system\|>", re.IGNORECASE),
    re.compile(r"```(prompt|system)", re.IGNORECASE),
]


class SecurityError(ValueError):
    """Raised when an operation violates security constraints."""
    pass


class SecurityGuard:
    """Enterprise defensive guards for document processing pipelines."""

    @staticmethod
    def validate_file_size(path: Path | str, max_bytes: int = MAX_ALLOWED_FILE_BYTES) -> None:
        """Validate that file size is within acceptable bounds to prevent memory exhaustion."""
        file_path = Path(path)
        if not file_path.exists():
            raise FileNotFoundError(f"File not found: {file_path}")
        size = file_path.stat().st_size
        if size > max_bytes:
            raise SecurityError(
                f"File {file_path.name} exceeds max allowed size of {max_bytes / (1024*1024):.1f} MB (got {size / (1024*1024):.2f} MB)"
            )

    @staticmethod
    def sanitize_text(text: str) -> str:
        """Sanitize raw document text, removing null bytes and dangerous unprintable controls."""
        if not isinstance(text, str):
            raise TypeError("Expected string input.")
        if len(text) > MAX_TEXT_CHARACTERS:
            text = text[:MAX_TEXT_CHARACTERS]
        # Remove null bytes and non-standard control chars (keep newline, carriage return, tab)
        sanitized = re.sub(r"[\x00-\x08\x0B\x0C\x0E-\x1F\x7F]", "", text)
        return sanitized

    @staticmethod
    def scan_for_prompt_injection(text: str) -> List[str]:
        """Detect potential prompt injection or jailbreak attempts in resume text."""
        flags: List[str] = []
        for pattern in PROMPT_INJECTION_PATTERNS:
            if pattern.search(text):
                flags.append(f"Potential prompt injection detected: '{pattern.pattern}'")
        return flags

    @staticmethod
    def sanitize_output_path(base_dir: Path | str, filename: str | Path) -> Path:
        """Resolve output path safely, preventing directory traversal vulnerabilities."""
        base = Path(base_dir).resolve()
        target = (base / filename).resolve()
        try:
            target.relative_to(base)
        except ValueError:
            raise SecurityError(f"Path traversal attempt detected: {filename}")
        return target
