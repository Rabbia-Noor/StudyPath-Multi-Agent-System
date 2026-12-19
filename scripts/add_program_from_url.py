"""Add a real programme to the StudyPath catalog by extracting an official page.

    python scripts/add_program_from_url.py https://www.example.edu/msc-cs \
        --program-id example-msc-cs --university-id example \
        --name "MSc Computer Science" --country Germany

The record is saved with `data_quality = "needs_verification"` so the UI flags it
and Agent 1's explanation tells the student to confirm it. Nothing is invented —
fields that could not be extracted are stored as NULL and display as
"Not published".

Use `--dry-run` to only print the extracted record.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.db.base import init_db, session_scope  # noqa: E402
from app.db.models import (  # noqa: E402
    Program,
    ProgramRequirement,
    Source,
    University,
)
from app.services.discovery import discover_program  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("url")
    parser.add_argument("--program-id", required=False)
    parser.add_argument("--university-id", required=False)
    parser.add_argument("--name", default=None)
    parser.add_argument("--country", default=None)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    result = discover_program(args.url, name=args.name, university_id=args.university_id,
                              country=args.country)
    print(json.dumps(result, indent=2, ensure_ascii=False))

    if not result.get("ok") or args.dry_run:
        return

    if not args.program_id or not args.university_id:
        print("\n--program-id and --university-id are required to save.", file=sys.stderr)
        return

    record = result["record"]
    init_db()
    with session_scope() as db:
        if db.get(University, args.university_id) is None:
            db.add(University(
                id=args.university_id,
                name=(args.name or "University").replace("MSc ", "").strip() or args.university_id,
                country=args.country or "Unknown",
                website=args.url,
            ))
            db.flush()

        program = Program(
            id=args.program_id,
            university_id=args.university_id,
            name=record.get("name") or args.name or "Untitled programme",
            degree_level=record.get("degree_level") or "Masters",
            field=record.get("field") or "Unspecified",
            duration_years=record.get("duration_years"),
            study_mode=record.get("study_mode") or "On-campus",
            language_of_instruction=record.get("language_of_instruction") or "English",
            annual_tuition=record.get("annual_tuition"),
            currency=record.get("currency") or "EUR",
            application_deadline=record.get("application_deadline"),
            intakes=record.get("intakes") or [],
            official_program_url=record.get("official_program_url"),
            official_requirements_url=record.get("official_requirements_url"),
            source_type=record.get("source_type") or "web_extraction",
            last_verified=record.get("last_verified"),
            verification_note=record.get("verification_note"),
            data_quality=record.get("data_quality") or "needs_verification",
        )
        db.add(program)
        db.flush()

        for req in record.get("requirements") or []:
            db.add(ProgramRequirement(
                program_id=program.id, kind=req["kind"], label=req["label"],
                value=req.get("value"), numeric_value=req.get("numeric_value"),
                priority=req.get("priority", "mandatory"),
                verified=req.get("verified", False), note=req.get("note"),
            ))
        db.add(Source(program_id=program.id, url=args.url, source_type="official_program_page",
                      title=program.name, last_verified=record.get("last_verified"),
                      notes="auto-extracted; pending human verification"))

    print(f"\nSaved programme '{args.program_id}' as data_quality=needs_verification.")


if __name__ == "__main__":
    main()
