"""Production CLI for Resume Parser & Document Formatter.

Provides robust command-line invocation, structured logging, audit validation,
and configurable export formats (JSON, DOCX, or both).
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
from pathlib import Path

from .formatter import create_profile
from .parser import parse_file

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)]
)
logger = logging.getLogger("resume_parser.cli")


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Enterprise Resume Parser & Profile Formatter CLI.",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument("input", help="Path to input resume document (PDF, DOCX, TXT)")
    parser.add_argument("--output-dir", default="outputs", help="Directory where artifacts will be written")
    parser.add_argument(
        "--format",
        choices=["all", "json", "docx"],
        default="all",
        help="Export format(s) to generate"
    )
    parser.add_argument("--validate-only", action="store_true", help="Perform parsing and validation without saving DOCX")
    parser.add_argument("--verbose", action="store_true", help="Enable verbose debug logging")
    return parser


def main() -> int:
    parser = build_arg_parser()
    args = parser.parse_args()

    if args.verbose:
        logging.getLogger().setLevel(logging.DEBUG)

    input_path = Path(args.input)
    if not input_path.exists():
        logger.error(f"Input file does not exist: {input_path}")
        return 1

    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    logger.info(f"Processing candidate document: {input_path.name}")
    try:
        parsed = parse_file(input_path)
    except Exception as exc:
        logger.error(f"Failed to process document: {exc}", exc_info=args.verbose)
        return 2

    # Validation summary
    scorecard = parsed.get("validation", {})
    completeness = scorecard.get("completeness_score", 0.0)
    confidence = scorecard.get("confidence_score", 0.0)
    logger.info(
        f"Parsed successfully: '{parsed.get('name', 'Unknown')}' | "
        f"Completeness: {completeness}% | Confidence: {confidence}%"
    )

    if scorecard.get("warnings"):
        for w in scorecard["warnings"]:
            logger.warning(f"Audit warning: {w}")

    if scorecard.get("security_flags"):
        for f in scorecard["security_flags"]:
            logger.warning(f"Security Alert: {f}")

    if args.validate_only:
        print(json.dumps(scorecard, indent=2))
        return 0

    # Write JSON
    if args.format in ("all", "json"):
        json_path = out_dir / f"{input_path.stem}_parsed.json"
        json_path.write_text(json.dumps(parsed, indent=2), encoding="utf-8")
        logger.info(f"Saved parsed JSON: {json_path}")

    # Write DOCX
    if args.format in ("all", "docx"):
        docx_path = out_dir / f"{input_path.stem}_profile.docx"
        create_profile(parsed, docx_path)
        logger.info(f"Saved standardized DOCX: {docx_path}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
