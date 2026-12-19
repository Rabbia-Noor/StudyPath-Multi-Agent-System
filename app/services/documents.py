"""Document storage, text extraction, type detection, gap analysis and CV review.

Honest scope (per the blueprint):
  * we check file presence, readability and extractable content
  * we never claim to verify authenticity of certificates
  * the CV reviewer only flags structural issues — it never invents experience
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.db.models import Document, DocumentRequirement

DOC_TYPES = [
    "transcript", "degree_certificate", "ielts", "toefl", "gre", "gmat", "cv", "sop",
    "recommendation_letter", "passport", "application_form", "portfolio", "other",
]

DOC_LABELS = {
    "transcript": "Academic transcript",
    "degree_certificate": "Degree / graduation certificate",
    "ielts": "IELTS score report",
    "toefl": "TOEFL score report",
    "gre": "GRE score report",
    "gmat": "GMAT score report",
    "cv": "Curriculum Vitae (CV)",
    "sop": "Statement of Purpose",
    "recommendation_letter": "Recommendation letter",
    "passport": "Passport / national ID",
    "application_form": "Application form",
    "portfolio": "Portfolio",
    "other": "Other document",
}

_MAX_TEXT = 60_000


# --------------------------------------------------------------------------- extraction
def extract_text(path: Path, content_type: str | None = None) -> tuple[str, bool]:
    """Return (text, extractable). Handles PDF, DOCX, TXT/MD."""
    suffix = path.suffix.lower()
    try:
        if suffix == ".pdf" or (content_type or "").endswith("pdf"):
            try:
                import pymupdf
            except ImportError:  # pragma: no cover
                import fitz as pymupdf  # type: ignore
            doc = pymupdf.open(str(path))
            text = "\n".join(page.get_text() for page in doc)
            doc.close()
            return text[:_MAX_TEXT], bool(text.strip())

        if suffix in (".docx", ".doc") or "word" in (content_type or ""):
            import docx  # python-docx
            d = docx.Document(str(path))
            parts = [p.text for p in d.paragraphs]
            for table in d.tables:
                for row in table.rows:
                    parts.append(" | ".join(cell.text for cell in row.cells))
            text = "\n".join(parts)
            return text[:_MAX_TEXT], bool(text.strip())

        if suffix in (".txt", ".md", ".rtf", ".csv") or (content_type or "").startswith("text/"):
            text = path.read_text(encoding="utf-8", errors="ignore")
            return text[:_MAX_TEXT], bool(text.strip())

        if suffix in (".png", ".jpg", ".jpeg", ".webp"):
            # images are accepted but no OCR is performed — reported honestly
            return "", False
    except Exception:  # noqa: BLE001
        return "", False
    return "", False


_SCORES = {
    "ielts": [
        r"(?:overall|band score)\D{0,20}(\d(?:\.\d)?)",
        r"ielts\D{0,40}?(\d\.\d|\d)\b",
    ],
    "toefl": [r"(?:total score|toefl)\D{0,25}(\d{2,3})"],
    "gre": [r"(?:verbal|quantitative|gre)\D{0,20}(\d{3})"],
    "cgpa": [r"(?:cgpa|gpa)\D{0,12}(\d(?:\.\d{1,2})?)\s*(?:/\s*(\d(?:\.\d)?))?"],
    "passport": [r"\b([A-Z]{1,2}\d{6,9})\b"],
}


def extract_facts(text: str, doc_type: str | None) -> dict[str, Any]:
    """Pull a few high-confidence facts out of the extracted text."""
    facts: dict[str, Any] = {}
    if not text:
        return facts
    low = text.lower()
    facts["chars"] = len(text)
    facts["words"] = len(text.split())
    facts["pages_hint"] = text.count("\f") + 1

    for key, patterns in _SCORES.items():
        for pat in patterns:
            m = re.search(pat, low)
            if m:
                try:
                    facts[key] = float(m.group(1))
                except (ValueError, IndexError):
                    pass
                break

    # crude but useful anchors
    if re.search(r"\b(19|20)\d{2}\b", text):
        facts["years_mentioned"] = sorted(set(re.findall(r"\b(?:19|20)\d{2}\b", text)))[:6]
    if "university" in low or "college" in low or "institute" in low:
        facts["institution_mentioned"] = True
    if doc_type == "cv":
        facts["sections"] = detect_cv_sections(text)
    return facts


_CV_SECTION_PATTERNS = {
    "contact": r"(email|e-mail|phone|linkedin|github|@)",
    "education": r"(education|academic background|qualification)",
    "experience": r"(experience|employment|work history|internship)",
    "projects": r"(project|portfolio|github)",
    "skills": r"(skills|technical skills|technologies|competenc)",
    "awards": r"(award|honou?r|scholarship|achievement|distinction)",
    "publications": r"(publication|paper|conference|journal|research)",
    "languages": r"(language|ielts|toefl)",
    "references": r"(reference|referee)",
}


def detect_cv_sections(text: str) -> dict[str, bool]:
    low = (text or "").lower()
    return {name: bool(re.search(pat, low)) for name, pat in _CV_SECTION_PATTERNS.items()}


# --------------------------------------------------------------------------- detection
_DETECT_RULES: list[tuple[str, list[str]]] = [
    ("ielts", ["ielts", "international english language testing", "band score"]),
    ("toefl", ["toefl", "test of english as a foreign language"]),
    ("gre", ["graduate record examination", "gre ", "quantitative reasoning", "verbal reasoning"]),
    ("gmat", ["gmat", "graduate management admission"]),
    ("cv", ["curriculum vitae", "resume", "work experience", "professional experience",
            "technical skills", "education"]),
    ("sop", ["statement of purpose", "personal statement", "motivation letter", "letter of motivation",
             "why i want to", "my research interests"]),
    ("recommendation_letter", ["recommendation letter", "letter of recommendation", "to whom it may concern",
                               "i am writing to recommend", "referee"]),
    ("transcript", ["transcript", "grade point", "cgpa", "gpa", "semester", "credits", "marks obtained"]),
    ("degree_certificate", ["degree", "convocation", "awarded the", "bachelor of", "master of",
                            "certificate of graduation", "has successfully completed"]),
    ("passport", ["passport", "republic of", "date of expiry", "place of birth", "nationality",
                  "machine readable zone"]),
]


def detect_type(text: str, filename: str = "") -> tuple[str, float]:
    """Heuristic document-type detection from extracted text + filename."""
    haystack = f"{filename} {text[:6000]}".lower()
    scores: dict[str, float] = {}
    for doc_type, keywords in _DETECT_RULES:
        hits = sum(1 for k in keywords if k in haystack)
        if hits:
            scores[doc_type] = scores.get(doc_type, 0.0) + hits / len(keywords)
    if not scores:
        return "other", 0.0
    best = max(scores, key=lambda k: scores[k])
    confidence = round(min(1.0, scores[best] * 1.4), 2)
    return best, confidence


# --------------------------------------------------------------------------- upload
def store_document(db: Session, user_id: str, filename: str, content: bytes,
                   content_type: str | None = None, declared_type: str | None = None) -> Document:
    safe_name = re.sub(r"[^A-Za-z0-9._-]", "_", Path(filename).name)[:120] or "upload.bin"
    user_dir = settings.upload_path / user_id
    user_dir.mkdir(parents=True, exist_ok=True)
    path = user_dir / f"{int(__import__('time').time() * 1000)}_{safe_name}"
    path.write_bytes(content)

    text, extractable = extract_text(path, content_type)
    detected, confidence = detect_type(text, safe_name)

    readability = "unknown"
    if text:
        readability = "ok" if len(text.strip()) > 60 else "low"
    elif path.suffix.lower() in (".pdf", ".docx", ".doc", ".txt", ".md"):
        readability = "unreadable"
    elif path.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp"):
        readability = "unknown"      # image: accepted, no OCR performed

    doc_type = detected if confidence >= 0.35 else (declared_type or "other")

    doc = Document(
        user_id=user_id, filename=safe_name, stored_path=str(path),
        content_type=content_type, size_bytes=len(content),
        declared_type=declared_type, detected_type=doc_type,
        detection_confidence=confidence, text_extractable=extractable,
        extracted_chars=len(text), extracted_text=text or None,
        extracted_facts=extract_facts(text, doc_type), readability=readability,
    )
    db.add(doc)
    db.commit()
    db.refresh(doc)
    return doc


def list_documents(db: Session, user_id: str) -> list[Document]:
    return list(db.execute(
        select(Document).where(Document.user_id == user_id).order_by(Document.created_at.desc())
    ).scalars().all())


def delete_document(db: Session, user_id: str, document_id: str) -> bool:
    doc = db.get(Document, document_id)
    if doc is None or doc.user_id != user_id:
        return False
    try:
        Path(doc.stored_path).unlink(missing_ok=True)
    except OSError:
        pass
    for row in db.execute(
        select(DocumentRequirement).where(DocumentRequirement.document_id == document_id)
    ).scalars().all():
        row.document_id = None
        row.status = "missing"
    db.delete(doc)
    db.commit()
    return True


def documents_by_type(db: Session, user_id: str) -> dict[str, Document]:
    out: dict[str, Document] = {}
    for doc in list_documents(db, user_id):
        key = doc.detected_type or doc.declared_type or "other"
        out.setdefault(key, doc)
    return out


# --------------------------------------------------------------------------- CV review
def review_cv(text: str) -> dict[str, Any]:
    """Structural CV feedback. Never invents or rewrites facts."""
    text = text or ""
    words = len(text.split())
    sections = detect_cv_sections(text)
    important = ["contact", "education", "experience", "projects", "skills"]
    present = [s for s, ok in sections.items() if ok]
    missing = [s for s in important if not sections.get(s)]

    suggestions: list[dict[str, Any]] = []
    if missing:
        suggestions.append({
            "severity": "high",
            "area": "structure",
            "message": "Add these sections: " + ", ".join(missing) + ".",
            "why": "Reviewers scan for them in order; a missing section is often an automatic reject.",
        })
    if words > 900:
        suggestions.append({
            "severity": "medium", "area": "length",
            "message": f"Your CV is about {words} words. Trim toward one page (≈500–700 words).",
            "why": "Master's admissions reviewers spend under a minute on a CV.",
        })
    if words and words < 180:
        suggestions.append({
            "severity": "medium", "area": "substance",
            "message": f"Your CV is only about {words} words. Add concrete project outcomes.",
            "why": "Too little detail makes it hard to judge your technical depth.",
        })
    if not re.search(r"\d+%|\b\d+x\b|\b\d+\s*(users|ms|seconds|k\b)", text.lower()):
        suggestions.append({
            "severity": "medium", "area": "impact",
            "message": "Quantify at least two project outcomes (latency, accuracy, users, dataset size).",
            "why": "Numbers turn a claim like “improved performance” into evidence.",
        })
    if not re.search(r"(github|gitlab|kaggle|portfolio|linkedin)", text.lower()):
        suggestions.append({
            "severity": "low", "area": "links",
            "message": "Add a GitHub / portfolio / LinkedIn link.",
            "why": "Programmes that evaluate projects want to see the code.",
        })
    if re.search(r"\b(i|my|me)\b", text):
        suggestions.append({
            "severity": "low", "area": "style",
            "message": "Use bullet fragments instead of first-person sentences.",
            "why": "Standard CV style is “Built X using Y”, not “I built X”.",
        })
    if not re.search(r"\b(20\d{2})\b", text):
        suggestions.append({
            "severity": "high", "area": "dates",
            "message": "Add dates to your education and experience entries.",
            "why": "Recruiters and admissions need a timeline to assess recency.",
        })

    score = 100
    score -= 12 * len(missing)
    score -= 8 * len([s for s in suggestions if s["severity"] == "high" and s["area"] != "structure"])
    score -= 5 * len([s for s in suggestions if s["severity"] == "medium"])
    score -= 2 * len([s for s in suggestions if s["severity"] == "low"])
    score = max(0, min(100, score))

    return {
        "score": score,
        "present_sections": present,
        "missing_sections": missing,
        "suggestions": suggestions,
        "word_count": words,
        "note": "Structural feedback only — StudyPath does not invent experience or achievements.",
    }
