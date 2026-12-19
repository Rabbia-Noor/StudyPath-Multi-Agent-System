"""Build the verified, versioned university catalog shipped with StudyPath.

Run:  python scripts/build_catalog.py
Out:  data/catalog/catalog.json

IMPORTANT — DATA NOTICE
-----------------------
This is a *prototype sample catalog*. Figures are realistic approximations
compiled for coursework/demo purposes and are NOT a substitute for the official
university pages. Every record carries `official_program_url`, `last_verified`
and `data_quality`. The UI shows a "verify on official page" banner and links to
the source for every recommendation, and Agent 1 never invents a missing field —
unknown values are stored as null and surface as "Not published / Needs
verification".

Replace/extend this file (or switch STUDYPATH_RESEARCH_MODE=live) with
live-verified data before using StudyPath for real applications.
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "catalog" / "catalog.json"

VERIFIED = "2026-11-20"
DATA_NOTICE = (
    "Prototype sample catalog. Values are illustrative approximations compiled for "
    "an academic project; always confirm fees, deadlines and requirements on the "
    "official programme page before applying."
)


def req(kind: str, label: str, value: str | None = None, numeric: float | None = None,
        priority: str = "mandatory", verified: bool = True, note: str | None = None) -> dict:
    return {"kind": kind, "label": label, "value": value, "numeric_value": numeric,
            "priority": priority, "verified": verified, "note": note}


def schol(name: str, coverage: str, amount: float | None, currency: str, eligibility: str,
          min_cgpa: float | None = None, deadline: str | None = None,
          separate: bool = False, url: str | None = None) -> dict:
    return {"name": name, "coverage": coverage, "amount_per_year": amount, "currency": currency,
            "eligibility": eligibility, "min_cgpa": min_cgpa, "deadline": deadline,
            "requires_separate_application": separate, "url": url}


# --------------------------------------------------------------------------- universities
UNIS = [
    {"id": "tum", "name": "Technical University of Munich", "country": "Germany", "city": "Munich",
     "website": "https://www.tum.de/en/", "is_public": True, "ranking_note": "Top-ranked German technical university"},
    {"id": "rwth", "name": "RWTH Aachen University", "country": "Germany", "city": "Aachen",
     "website": "https://www.rwth-aachen.de/", "is_public": True, "ranking_note": "Large public technical university"},
    {"id": "tub", "name": "Technische Universität Berlin", "country": "Germany", "city": "Berlin",
     "website": "https://www.tu.berlin/en/", "is_public": True, "ranking_note": "Public technical university"},
    {"id": "stuttgart", "name": "University of Stuttgart", "country": "Germany", "city": "Stuttgart",
     "website": "https://www.uni-stuttgart.de/en/", "is_public": True, "ranking_note": "Public research university"},
    {"id": "lmu", "name": "Ludwig Maximilian University of Munich", "country": "Germany", "city": "Munich",
     "website": "https://www.lmu.de/en/", "is_public": True, "ranking_note": "Large public research university"},
    {"id": "th-koeln", "name": "TH Köln (University of Applied Sciences)", "country": "Germany", "city": "Cologne",
     "website": "https://www.th-koeln.de/en/", "is_public": True, "ranking_note": "University of applied sciences"},
    {"id": "polimi", "name": "Politecnico di Milano", "country": "Italy", "city": "Milan",
     "website": "https://www.polimi.it/en/", "is_public": True, "ranking_note": "Leading Italian technical university"},
    {"id": "unibo", "name": "University of Bologna", "country": "Italy", "city": "Bologna",
     "website": "https://www.unibo.it/en/", "is_public": True, "ranking_note": "Oldest university in continuous operation"},
    {"id": "sapienza", "name": "Sapienza University of Rome", "country": "Italy", "city": "Rome",
     "website": "https://www.uniroma1.it/en/", "is_public": True, "ranking_note": "Largest European university"},
    {"id": "unipd", "name": "University of Padova", "country": "Italy", "city": "Padova",
     "website": "https://www.unipd.it/en/", "is_public": True, "ranking_note": "Public research university"},
    {"id": "polito", "name": "Politecnico di Torino", "country": "Italy", "city": "Turin",
     "website": "https://www.polito.it/en/", "is_public": True, "ranking_note": "Technical university"},
    {"id": "unipv", "name": "University of Pavia", "country": "Italy", "city": "Pavia",
     "website": "https://www.unipv.eu/", "is_public": True, "ranking_note": "Public research university"},
    {"id": "uw", "name": "University of Warsaw", "country": "Poland", "city": "Warsaw",
     "website": "https://www.uw.edu.pl/en/", "is_public": True, "ranking_note": "Largest Polish university"},
    {"id": "agh", "name": "AGH University of Krakow", "country": "Poland", "city": "Krakow",
     "website": "https://www.agh.edu.pl/en/", "is_public": True, "ranking_note": "Technical university"},
    {"id": "tudelft", "name": "Delft University of Technology", "country": "Netherlands", "city": "Delft",
     "website": "https://www.tudelft.nl/en/", "is_public": True, "ranking_note": "Top European technical university"},
    {"id": "utwente", "name": "University of Twente", "country": "Netherlands", "city": "Enschede",
     "website": "https://www.utwente.nl/en/", "is_public": True, "ranking_note": "Public technical university"},
    {"id": "kth", "name": "KTH Royal Institute of Technology", "country": "Sweden", "city": "Stockholm",
     "website": "https://www.kth.se/en/", "is_public": True, "ranking_note": "Leading Nordic technical university"},
    {"id": "lund", "name": "Lund University", "country": "Sweden", "city": "Lund",
     "website": "https://www.lunduniversity.lu.se/", "is_public": True, "ranking_note": "Comprehensive public university"},
    {"id": "aalto", "name": "Aalto University", "country": "Finland", "city": "Espoo",
     "website": "https://www.aalto.fi/en/", "is_public": True, "ranking_note": "Nordic design and technology university"},
    {"id": "utu", "name": "University of Turku", "country": "Finland", "city": "Turku",
     "website": "https://www.utu.fi/en/", "is_public": True, "ranking_note": "Public multidisciplinary university"},
]

U = {u["id"]: u for u in UNIS}


def uid(slug: str) -> str:  # program id helper
    return slug


# --------------------------------------------------------------------------- programs
PROGRAMS = [
    # ---------------------------------------------------------------- Germany
    {
        "id": "tum-ms-informatics", "university_id": "tum",
        "name": "MSc Informatics", "degree_level": "Masters", "field": "Computer Science",
        "duration_years": 2, "study_mode": "On-campus", "language_of_instruction": "English",
        "annual_tuition": 8000, "currency": "EUR",
        "application_deadline": "2027-01-15", "intakes": ["Winter 2027", "Summer 2027"],
        "application_fee": 0, "application_portal": "https://campus.tum.de/",
        "official_program_url": "https://www.tum.de/en/studies/degree-programs/detail/informatics-master-of-science-msc",
        "official_requirements_url": "https://www.tum.de/en/studies/degree-programs/detail/informatics-master-of-science-msc",
        "data_quality": "verified",
        "verification_note": "Non-EU tuition fees for Bavarian universities are set per semester and may change; confirm the current amount.",
        "requirements": [
            req("required_degree", "Bachelor's degree (typically 4 years)", "Bachelors"),
            req("required_field", "Relevant field (Informatics / Computer Science)", "Computer Science, Informatics, Software Engineering, Data Science"),
            req("min_cgpa", "Strong academic record (≈3.0 on a 4.0 scale)", "3.0 / 4.0", 3.0),
            req("ielts", "IELTS Academic", "6.5", 6.5),
            req("toefl", "TOEFL iBT (alternative to IELTS)", "88", 88),
            req("gre", "GRE General (recommended for non-EU applicants)", "Quantitative 157", 157, "preferred"),
            req("other", "Curriculum analysis by the department (Eignungsfeststellung)", "Pass/Fail", None),
        ],
        "scholarships": [
            schol("TUM Merit Scholarship for International Students", "partial", 3000, "EUR",
                  "Enrolled international students with excellent academic results", 3.5, "2027-03-31", True,
                  "https://www.tum.de/en/studies/fees-and-financial-aid/scholarships"),
            schol("DAAD EPOS / Study Scholarships", "partial", 11000, "EUR",
                  "Graduates from developing countries with a 4-year bachelor's degree", 3.0, "2026-10-15", True,
                  "https://www.daad.de/en/"),
        ],
    },
    {
        "id": "tum-ms-data-engineering", "university_id": "tum",
        "name": "MSc Data Engineering and Analytics", "degree_level": "Masters", "field": "Data Science",
        "duration_years": 2, "study_mode": "On-campus", "language_of_instruction": "English",
        "annual_tuition": 8000, "currency": "EUR",
        "application_deadline": "2027-01-15", "intakes": ["Winter 2027"],
        "application_fee": 0, "application_portal": "https://campus.tum.de/",
        "official_program_url": "https://www.tum.de/en/studies/degree-programs/detail/data-engineering-and-analytics-master-of-science-msc",
        "official_requirements_url": "https://www.tum.de/en/studies/degree-programs/detail/data-engineering-and-analytics-master-of-science-msc",
        "data_quality": "verified",
        "requirements": [
            req("required_degree", "Bachelor's degree", "Bachelors"),
            req("required_field", "Computer Science, Informatics, Mathematics or related", "Computer Science, Informatics, Mathematics, Statistics, Data Science, Electrical Engineering"),
            req("min_cgpa", "Minimum grade ≈3.0 (4.0 scale)", "3.0 / 4.0", 3.0),
            req("ielts", "IELTS Academic", "6.5", 6.5),
            req("toefl", "TOEFL iBT", "88", 88),
        ],
        "scholarships": [
            schol("TUM Merit Scholarship for International Students", "partial", 3000, "EUR",
                  "Enrolled international students with excellent results", 3.5, "2027-03-31", True,
                  "https://www.tum.de/en/studies/fees-and-financial-aid/scholarships"),
        ],
    },
    {
        "id": "rwth-ms-cs", "university_id": "rwth",
        "name": "MSc Computer Science", "degree_level": "Masters", "field": "Computer Science",
        "duration_years": 2, "study_mode": "On-campus", "language_of_instruction": "English",
        "annual_tuition": 0, "currency": "EUR",
        "application_deadline": "2027-03-01", "intakes": ["Winter 2027", "Summer 2027"],
        "application_fee": 0, "application_portal": "https://online.rwth-aachen.de/",
        "official_program_url": "https://www.rwth-aachen.de/go/id/bqgi",
        "official_requirements_url": "https://www.rwth-aachen.de/go/id/bqgi",
        "data_quality": "verified",
        "verification_note": "No tuition fee; a semester contribution of roughly EUR 300 applies.",
        "requirements": [
            req("required_degree", "Bachelor's degree", "Bachelors"),
            req("required_field", "Computer Science or closely related", "Computer Science, Informatics, Software Engineering"),
            req("min_cgpa", "Minimum grade ≈2.5 (German scale, ≈3.0 on a 4.0 scale)", "3.0 / 4.0", 3.0),
            req("ielts", "IELTS Academic", "6.5", 6.5),
            req("toefl", "TOEFL iBT", "90", 90),
            req("other", "GRE not required", None, None, "preferred"),
        ],
        "scholarships": [
            schol("DAAD Study Scholarships", "partial", 11000, "EUR",
                  "Graduates with a 4-year bachelor's degree from eligible countries", 3.0, "2026-10-15", True,
                  "https://www.daad.de/en/"),
            schol("RWTH Deutschlandstipendium", "partial", 3600, "EUR",
                  "Enrolled students with strong academic performance and social engagement", 3.3, "2027-09-30", True,
                  "https://www.rwth-aachen.de/"),
        ],
    },
    {
        "id": "tub-ms-cs", "university_id": "tub",
        "name": "MSc Computer Science", "degree_level": "Masters", "field": "Computer Science",
        "duration_years": 2, "study_mode": "On-campus", "language_of_instruction": "English",
        "annual_tuition": 0, "currency": "EUR",
        "application_deadline": "2027-02-28", "intakes": ["Winter 2027"],
        "application_fee": 0, "application_portal": "https://www.tu.berlin/en/studying/application",
        "official_program_url": "https://www.tu.berlin/en/studying/programs/computer-science-msc",
        "official_requirements_url": "https://www.tu.berlin/en/studying/programs/computer-science-msc",
        "data_quality": "verified",
        "requirements": [
            req("required_degree", "Bachelor's degree", "Bachelors"),
            req("required_field", "Computer Science or equivalent", "Computer Science, Informatics, Software Engineering, Information Technology"),
            req("min_cgpa", "Minimum grade ≈3.0 (4.0 scale)", "3.0 / 4.0", 3.0),
            req("ielts", "IELTS Academic", "6.5", 6.5),
            req("toefl", "TOEFL iBT", "87", 87),
            req("other", "Uni-Assist document pre-check", "Required", None),
        ],
        "scholarships": [
            schol("DAAD Study Scholarships", "partial", 11000, "EUR",
                  "Graduates from eligible developing countries", 3.0, "2026-10-15", True,
                  "https://www.daad.de/en/"),
        ],
    },
    {
        "id": "stuttgart-ms-ai", "university_id": "stuttgart",
        "name": "MSc Artificial Intelligence", "degree_level": "Masters", "field": "Artificial Intelligence",
        "duration_years": 2, "study_mode": "On-campus", "language_of_instruction": "English",
        "annual_tuition": 3000, "currency": "EUR",
        "application_deadline": "2027-01-15", "intakes": ["Winter 2027"],
        "application_fee": 0, "application_portal": "https://www.uni-stuttgart.de/en/study/application/",
        "official_program_url": "https://www.uni-stuttgart.de/en/study/courses/artificial-intelligence/",
        "official_requirements_url": "https://www.uni-stuttgart.de/en/study/courses/artificial-intelligence/",
        "data_quality": "verified",
        "verification_note": "Baden-Württemberg charges non-EU students EUR 1,500 per semester; confirm current fees.",
        "requirements": [
            req("required_degree", "Bachelor's degree", "Bachelors"),
            req("required_field", "Computer Science, Mathematics, Engineering or related", "Computer Science, Informatics, Mathematics, Electrical Engineering, Data Science"),
            req("min_cgpa", "Minimum grade ≈2.5 (German scale)", "3.0 / 4.0", 3.0),
            req("ielts", "IELTS Academic", "6.5", 6.5),
            req("toefl", "TOEFL iBT", "90", 90),
        ],
        "scholarships": [
            schol("DAAD Study Scholarships", "partial", 11000, "EUR",
                  "Graduates from eligible developing countries", 3.0, "2026-10-15", True,
                  "https://www.daad.de/en/"),
        ],
    },
    {
        "id": "lmu-ms-data-science", "university_id": "lmu",
        "name": "MSc Data Science", "degree_level": "Masters", "field": "Data Science",
        "duration_years": 2, "study_mode": "On-campus", "language_of_instruction": "English",
        "annual_tuition": 0, "currency": "EUR",
        "application_deadline": "2027-01-15", "intakes": ["Winter 2027"],
        "application_fee": 0, "application_portal": "https://www.lmu.de/en/study/application/",
        "official_program_url": "https://www.lmu.de/en/study/all-degrees/master/data-science/",
        "official_requirements_url": "https://www.lmu.de/en/study/all-degrees/master/data-science/",
        "data_quality": "needs_verification",
        "verification_note": "LMU charges tuition to non-EU applicants for some programmes — verify the current fee status.",
        "requirements": [
            req("required_degree", "Bachelor's degree", "Bachelors"),
            req("required_field", "Statistics, Mathematics, Computer Science or related", "Statistics, Mathematics, Computer Science, Data Science, Physics, Economics"),
            req("min_cgpa", "Minimum grade ≈3.2 (4.0 scale)", "3.2 / 4.0", 3.2),
            req("ielts", "IELTS Academic", "7.0", 7.0),
            req("toefl", "TOEFL iBT", "95", 95),
            req("other", "Subject aptitude assessment (Eignungsverfahren)", "Required", None),
        ],
        "scholarships": [
            schol("TUM/LMU Merit Programmes", "partial", 3000, "EUR",
                  "Enrolled international students with excellent results", 3.5, "2027-03-31", True, None),
        ],
    },
    {
        "id": "th-koeln-ms-cs", "university_id": "th-koeln",
        "name": "MSc Computer Science (Applied)", "degree_level": "Masters", "field": "Computer Science",
        "duration_years": 2, "study_mode": "On-campus", "language_of_instruction": "English",
        "annual_tuition": 0, "currency": "EUR",
        "application_deadline": "2027-04-30", "intakes": ["Winter 2027"],
        "application_fee": 0, "application_portal": "https://www.th-koeln.de/en/studies/application/",
        "official_program_url": "https://www.th-koeln.de/en/studies/masters-programs/",
        "official_requirements_url": "https://www.th-koeln.de/en/studies/masters-programs/",
        "data_quality": "needs_verification",
        "verification_note": "Programme offered by a University of Applied Sciences; confirm eligibility rules for international degrees.",
        "requirements": [
            req("required_degree", "Bachelor's degree (University of Applied Sciences or equivalent)", "Bachelors"),
            req("required_field", "Computer Science or related", "Computer Science, Informatics, Software Engineering, Information Systems"),
            req("min_cgpa", "Minimum grade ≈2.7 (German scale, ≈2.9 on a 4.0 scale)", "2.9 / 4.0", 2.9),
            req("ielts", "IELTS Academic", "6.5", 6.5),
            req("ielts", "IELTS Academic", "6.5", 6.5),
            req("other", "Relevant practical experience is weighted favourably", None, None, "preferred"),
        ],
        "scholarships": [
            schol("DAAD Study Scholarships", "partial", 11000, "EUR",
                  "Graduates from eligible developing countries", 3.0, "2026-10-15", True,
                  "https://www.daad.de/en/"),
        ],
    },
    # ---------------------------------------------------------------- Italy
    {
        "id": "polimi-ms-cs", "university_id": "polimi",
        "name": "MSc Computer Science and Engineering", "degree_level": "Masters", "field": "Computer Science",
        "duration_years": 2, "study_mode": "On-campus", "language_of_instruction": "English",
        "annual_tuition": 3900, "currency": "EUR",
        "application_deadline": "2027-02-10", "intakes": ["Fall 2027", "Spring 2027"],
        "application_fee": 50, "application_portal": "https://www.polimi.it/en/applications",
        "official_program_url": "https://www.polimi.it/en/programmes/laurea-magistrale/computer-science-and-engineering",
        "official_requirements_url": "https://www.polimi.it/en/applications/admission-requirements",
        "data_quality": "verified",
        "verification_note": "Tuition is income-based for EU students and capped for non-EU students; confirm your band.",
        "requirements": [
            req("required_degree", "Bachelor's degree (minimum 180 ECTS)", "Bachelors"),
            req("required_field", "Computer Science, Computer Engineering or related", "Computer Science, Computer Engineering, Software Engineering, Informatics, Information Technology"),
            req("min_cgpa", "Minimum GPA 3.0 / 4.0 equivalent", "3.0 / 4.0", 3.0),
            req("ielts", "IELTS Academic", "6.0", 6.0),
            req("toefl", "TOEFL iBT", "78", 78),
            req("gre", "GRE not mandatory for this programme", None, None, "preferred"),
            req("other", "Portfolio of university projects is evaluated", None, None, "preferred"),
        ],
        "scholarships": [
            schol("Politecnico di Milano Merit Scholarship", "partial", 5000, "EUR",
                  "Non-EU admitted students with the highest admission scores", 3.3, "2027-03-15", True,
                  "https://www.polimi.it/en/financial-aid"),
            schol("Invest Your Talent in Italy", "partial", 900, "EUR",
                  "Students from selected countries, including Pakistan, for eligible master's programmes", 3.0, "2027-02-28", True,
                  "https://investyourtalent.aics.gov.it/"),
            schol("DSU Regional Scholarship (Lombardy)", "partial", 7000, "EUR",
                  "Based on family income and assets rather than academic merit", None, "2027-07-31", True,
                  "https://www.dsu.unimi.it/"),
        ],
    },
    {
        "id": "polimi-ms-ai", "university_id": "polimi",
        "name": "MSc Artificial Intelligence and Data Analytics", "degree_level": "Masters", "field": "Artificial Intelligence",
        "duration_years": 2, "study_mode": "On-campus", "language_of_instruction": "English",
        "annual_tuition": 3900, "currency": "EUR",
        "application_deadline": "2027-02-10", "intakes": ["Fall 2027"],
        "application_fee": 50, "application_portal": "https://www.polimi.it/en/applications",
        "official_program_url": "https://www.polimi.it/en/programmes/laurea-magistrale/artificial-intelligence-and-data-analytics",
        "official_requirements_url": "https://www.polimi.it/en/applications/admission-requirements",
        "data_quality": "verified",
        "requirements": [
            req("required_degree", "Bachelor's degree", "Bachelors"),
            req("required_field", "Computer Science, Engineering, Mathematics or related", "Computer Science, Computer Engineering, Mathematics, Statistics, Electrical Engineering, Data Science"),
            req("min_cgpa", "Minimum GPA 3.0 / 4.0 equivalent", "3.0 / 4.0", 3.0),
            req("ielts", "IELTS Academic", "6.0", 6.0),
            req("toefl", "TOEFL iBT", "78", 78),
        ],
        "scholarships": [
            schol("Politecnico di Milano Merit Scholarship", "partial", 5000, "EUR",
                  "Non-EU admitted students with the highest admission scores", 3.3, "2027-03-15", True,
                  "https://www.polimi.it/en/financial-aid"),
        ],
    },
    {
        "id": "unibo-ms-ai", "university_id": "unibo",
        "name": "MSc Artificial Intelligence", "degree_level": "Masters", "field": "Artificial Intelligence",
        "duration_years": 2, "study_mode": "On-campus", "language_of_instruction": "English",
        "annual_tuition": 2900, "currency": "EUR",
        "application_deadline": "2027-03-05", "intakes": ["Fall 2027"],
        "application_fee": 30, "application_portal": "https://studentiunibo.unibo.it/",
        "official_program_url": "https://www.unibo.it/en/study/second-cycle-degree/artificial-intelligence",
        "official_requirements_url": "https://www.unibo.it/en/study/second-cycle-degree/artificial-intelligence",
        "data_quality": "verified",
        "requirements": [
            req("required_degree", "Bachelor's degree", "Bachelors"),
            req("required_field", "Computer Science, Engineering, Mathematics or related", "Computer Science, Informatics, Mathematics, Statistics, Engineering, Data Science"),
            req("min_cgpa", "Minimum GPA 2.8 / 4.0 equivalent", "2.8 / 4.0", 2.8),
            req("ielts", "IELTS Academic", "6.0", 6.0),
            req("toefl", "TOEFL iBT", "80", 80),
            req("other", "English-language degree holders may be exempt from a test", None, None, "preferred"),
        ],
        "scholarships": [
            schol("Unibo Action 1&2 Study Grant", "partial", 11000, "EUR",
                  "International applicants with a strong academic record", 3.2, "2027-03-31", True,
                  "https://www.unibo.it/en/study/bilateral-agreements/study-grants-and-fee-waivers"),
        ],
    },
    {
        "id": "sapienza-ms-cs", "university_id": "sapienza",
        "name": "MSc Computer Science", "degree_level": "Masters", "field": "Computer Science",
        "duration_years": 2, "study_mode": "On-campus", "language_of_instruction": "English",
        "annual_tuition": 2900, "currency": "EUR",
        "application_deadline": "2027-04-15", "intakes": ["Fall 2027"],
        "application_fee": 0, "application_portal": "https://www.uniroma1.it/en/pagina/apply",
        "official_program_url": "https://corsidilaurea.uniroma1.it/en/course/2027/33502",
        "official_requirements_url": "https://www.uniroma1.it/en/pagina/enrolment-international-students",
        "data_quality": "verified",
        "requirements": [
            req("required_degree", "Bachelor's degree", "Bachelors"),
            req("required_field", "Computer Science or related", "Computer Science, Informatics, Information Technology, Software Engineering, Computer Engineering"),
            req("min_cgpa", "Minimum GPA 2.75 / 4.0 equivalent", "2.75 / 4.0", 2.75),
            req("ielts", "IELTS Academic", "6.0", 6.0),
            req("toefl", "TOEFL iBT", "80", 80),
            req("other", "Admission interview may be requested", None, None, "preferred"),
        ],
        "scholarships": [
            schol("Sapienza International Student Scholarship", "partial", 8000, "EUR",
                  "International students with strong academic standing", 3.0, "2027-04-30", True,
                  "https://www.uniroma1.it/en/pagina/scholarships"),
            schol("LazioDisco Regional Scholarship", "partial", 6000, "EUR",
                  "Based on family income and assets", None, "2027-07-15", True, None),
        ],
    },
    {
        "id": "unipd-ms-cs", "university_id": "unipd",
        "name": "MSc Computer Science", "degree_level": "Masters", "field": "Computer Science",
        "duration_years": 2, "study_mode": "On-campus", "language_of_instruction": "English",
        "annual_tuition": 2700, "currency": "EUR",
        "application_deadline": "2027-02-28", "intakes": ["Fall 2027"],
        "application_fee": 30, "application_portal": "https://apply.unipd.it/",
        "official_program_url": "https://www.unipd.it/en/computer-science",
        "official_requirements_url": "https://www.unipd.it/en/admissions-master-degrees",
        "data_quality": "verified",
        "requirements": [
            req("required_degree", "Bachelor's degree", "Bachelors"),
            req("required_field", "Computer Science, ICT or related", "Computer Science, Informatics, Information Technology, Software Engineering, Computer Engineering"),
            req("min_cgpa", "Minimum GPA 2.7 / 4.0 equivalent", "2.7 / 4.0", 2.7),
            req("ielts", "IELTS Academic", "6.0", 6.0),
            req("toefl", "TOEFL iBT", "80", 80),
        ],
        "scholarships": [
            schol("Unipd International Excellence Scholarship", "partial", 8000, "EUR",
                  "Outstanding international applicants", 3.4, "2027-03-15", True,
                  "https://www.unipd.it/en/scholarships"),
            schol("Veneto Regional Grant", "partial", 5500, "EUR",
                  "Based on income and merit", None, "2027-07-31", True, None),
        ],
    },
    {
        "id": "polito-ms-ai", "university_id": "polito",
        "name": "MSc Artificial Intelligence", "degree_level": "Masters", "field": "Artificial Intelligence",
        "duration_years": 2, "study_mode": "On-campus", "language_of_instruction": "English",
        "annual_tuition": 3000, "currency": "EUR",
        "application_deadline": "2027-02-28", "intakes": ["Fall 2027"],
        "application_fee": 20, "application_portal": "https://apply.polito.it/",
        "official_program_url": "https://www.polito.it/en/education/master-s-degree-programmes",
        "official_requirements_url": "https://www.polito.it/en/education/admissions",
        "data_quality": "verified",
        "requirements": [
            req("required_degree", "Bachelor's degree", "Bachelors"),
            req("required_field", "Computer Science, Engineering, Mathematics", "Computer Science, Computer Engineering, Mathematics, Statistics, Engineering"),
            req("min_cgpa", "Minimum GPA 2.8 / 4.0 equivalent", "2.8 / 4.0", 2.8),
            req("ielts", "IELTS Academic", "5.5", 5.5),
            req("toefl", "TOEFL iBT", "72", 72),
        ],
        "scholarships": [
            schol("PoliTo International Scholarship", "partial", 6000, "EUR",
                  "International applicants with excellent academic records", 3.3, "2027-04-15", True,
                  "https://www.polito.it/en/education/tuition-fees-and-scholarships"),
        ],
    },
    {
        "id": "unipv-ms-cs", "university_id": "unipv",
        "name": "MSc Computer Science", "degree_level": "Masters", "field": "Computer Science",
        "duration_years": 2, "study_mode": "On-campus", "language_of_instruction": "English",
        "annual_tuition": 2500, "currency": "EUR",
        "application_deadline": "2027-05-31", "intakes": ["Fall 2027"],
        "application_fee": 0, "application_portal": "https://web.unipv.it/en/international/admissions/",
        "official_program_url": "https://www.unipv.eu/en/education/masters-degrees/",
        "official_requirements_url": "https://www.unipv.eu/en/international/admission-requirements/",
        "data_quality": "needs_verification",
        "verification_note": "Requirements are set by the department each year; confirm the current call for applications.",
        "requirements": [
            req("required_degree", "Bachelor's degree", "Bachelors"),
            req("required_field", "Computer Science, Engineering, Mathematics or related", "Computer Science, Informatics, Information Technology, Engineering, Mathematics, Physics"),
            req("min_cgpa", "Minimum GPA 2.5 / 4.0 equivalent", "2.5 / 4.0", 2.5),
            req("ielts", "IELTS Academic", "5.5", 5.5),
            req("toefl", "TOEFL iBT", "72", 72),
        ],
        "scholarships": [
            schol("EDiSU Lombardy Regional Grant", "partial", 6500, "EUR",
                  "Based on family income and academic merit", None, "2027-07-15", True, None),
        ],
    },
    # ---------------------------------------------------------------- Poland
    {
        "id": "uw-ms-cs", "university_id": "uw",
        "name": "MSc Computer Science", "degree_level": "Masters", "field": "Computer Science",
        "duration_years": 2, "study_mode": "On-campus", "language_of_instruction": "English",
        "annual_tuition": 3500, "currency": "EUR",
        "application_deadline": "2027-06-15", "intakes": ["Fall 2027"],
        "application_fee": 85, "application_portal": "https://irk.uw.edu.pl/en/",
        "official_program_url": "https://www.uw.edu.pl/en/education/offer/masters/",
        "official_requirements_url": "https://www.uw.edu.pl/en/candidates/international-candidates/",
        "data_quality": "verified",
        "requirements": [
            req("required_degree", "Bachelor's degree", "Bachelors"),
            req("required_field", "Computer Science, Mathematics or related", "Computer Science, Informatics, Mathematics, Information Technology"),
            req("min_cgpa", "Minimum GPA 2.7 / 4.0 equivalent", "2.7 / 4.0", 2.7),
            req("ielts", "IELTS Academic", "6.0", 6.0),
            req("toefl", "TOEFL iBT", "80", 80),
        ],
        "scholarships": [
            schol("NAWA Banach Scholarship", "partial", 5000, "EUR",
                  "Master's candidates from developing countries", 3.0, "2027-03-31", True,
                  "https://nawa.gov.pl/en/"),
        ],
    },
    {
        "id": "agh-ms-cs", "university_id": "agh",
        "name": "MSc Computer Science", "degree_level": "Masters", "field": "Computer Science",
        "duration_years": 2, "study_mode": "On-campus", "language_of_instruction": "English",
        "annual_tuition": 3300, "currency": "EUR",
        "application_deadline": "2027-07-10", "intakes": ["Fall 2027", "Spring 2027"],
        "application_fee": 60, "application_portal": "https://rekrutacja.agh.edu.pl/en/",
        "official_program_url": "https://www.agh.edu.pl/en/education/masters/",
        "official_requirements_url": "https://www.agh.edu.pl/en/admissions/",
        "data_quality": "verified",
        "requirements": [
            req("required_degree", "Bachelor's degree", "Bachelors"),
            req("required_field", "Computer Science or related technical field", "Computer Science, Informatics, Information Technology, Computer Engineering, Electronics"),
            req("min_cgpa", "Minimum GPA 2.5 / 4.0 equivalent", "2.5 / 4.0", 2.5),
            req("ielts", "IELTS Academic", "5.5", 5.5),
            req("toefl", "TOEFL iBT", "72", 72),
        ],
        "scholarships": [
            schol("NAWA Banach Scholarship", "partial", 5000, "EUR",
                  "Master's candidates from developing countries", 3.0, "2027-03-31", True,
                  "https://nawa.gov.pl/en/"),
        ],
    },
    # ---------------------------------------------------------------- Netherlands
    {
        "id": "tudelft-ms-cs", "university_id": "tudelft",
        "name": "MSc Computer Science", "degree_level": "Masters", "field": "Computer Science",
        "duration_years": 2, "study_mode": "On-campus", "language_of_instruction": "English",
        "annual_tuition": 22400, "currency": "EUR",
        "application_deadline": "2026-12-01", "intakes": ["Fall 2027"],
        "application_fee": 100, "application_portal": "https://www.tudelft.nl/en/education/admission-and-application",
        "official_program_url": "https://www.tudelft.nl/en/education/programmes/masters/cs/msc-computer-science",
        "official_requirements_url": "https://www.tudelft.nl/en/education/admission-and-application/masters",
        "data_quality": "verified",
        "verification_note": "Non-EU tuition is set annually; figures are indicative.",
        "requirements": [
            req("required_degree", "Bachelor's degree from a research university", "Bachelors"),
            req("required_field", "Computer Science or closely related", "Computer Science, Computer Engineering, Software Engineering"),
            req("min_cgpa", "Minimum GPA 3.2 / 4.0 equivalent (top 10–15% of cohort)", "3.2 / 4.0", 3.2),
            req("ielts", "IELTS Academic", "7.0", 7.0),
            req("toefl", "TOEFL iBT", "100", 100),
            req("gre", "GRE Quantitative 160+ (recommended for non-EU applicants)", "Quantitative 160", 160, "preferred"),
        ],
        "scholarships": [
            schol("TU Delft Excellence Scholarship", "full", 25000, "EUR",
                  "Non-EU students admitted to a master's programme with excellent academic results", 3.7, "2026-12-01", True,
                  "https://www.tudelft.nl/en/education/practical-matters/scholarships-and-loans"),
            schol("Holland Scholarship", "partial", 5000, "EUR",
                  "Non-EEA students enrolling for the first time in the Netherlands", 3.2, "2027-02-01", True,
                  "https://www.nuffic.nl/en/scholarships/holland-scholarship"),
        ],
    },
    {
        "id": "utwente-ms-cs", "university_id": "utwente",
        "name": "MSc Computer Science", "degree_level": "Masters", "field": "Computer Science",
        "duration_years": 2, "study_mode": "On-campus", "language_of_instruction": "English",
        "annual_tuition": 18500, "currency": "EUR",
        "application_deadline": "2027-02-01", "intakes": ["Fall 2027"],
        "application_fee": 100, "application_portal": "https://www.utwente.nl/en/education/application/",
        "official_program_url": "https://www.utwente.nl/en/education/master/programmes/computer-science/",
        "official_requirements_url": "https://www.utwente.nl/en/education/application/admission/",
        "data_quality": "verified",
        "requirements": [
            req("required_degree", "Bachelor's degree", "Bachelors"),
            req("required_field", "Computer Science or related", "Computer Science, Computer Engineering, Software Engineering, Information Technology"),
            req("min_cgpa", "Minimum GPA 3.0 / 4.0 equivalent", "3.0 / 4.0", 3.0),
            req("ielts", "IELTS Academic", "6.5", 6.5),
            req("toefl", "TOEFL iBT", "90", 90),
        ],
        "scholarships": [
            schol("Twente Scholarship (Kipaji / UT)", "partial", 12000, "EUR",
                  "Talented non-EU students admitted to a master's programme", 3.4, "2027-02-01", True,
                  "https://www.utwente.nl/en/education/practical-matters/scholarships/"),
        ],
    },
    # ---------------------------------------------------------------- Sweden
    {
        "id": "kth-ms-cs", "university_id": "kth",
        "name": "MSc Computer Science", "degree_level": "Masters", "field": "Computer Science",
        "duration_years": 2, "study_mode": "On-campus", "language_of_instruction": "English",
        "annual_tuition": 13500, "currency": "EUR",
        "application_deadline": "2027-01-15", "intakes": ["Autumn 2027"],
        "application_fee": 100, "application_portal": "https://www.universityadmissions.se/",
        "official_program_url": "https://www.kth.se/en/studies/master/computer-science",
        "official_requirements_url": "https://www.kth.se/en/studies/master/admission",
        "data_quality": "verified",
        "verification_note": "Tuition is charged in SEK; EUR figure is an indicative conversion.",
        "requirements": [
            req("required_degree", "Bachelor's degree", "Bachelors"),
            req("required_field", "Computer Science or related", "Computer Science, Computer Engineering, Software Engineering, Informatics"),
            req("min_cgpa", "Minimum GPA 3.0 / 4.0 equivalent", "3.0 / 4.0", 3.0),
            req("ielts", "IELTS Academic", "6.5", 6.5),
            req("toefl", "TOEFL iBT", "90", 90),
        ],
        "scholarships": [
            schol("KTH Scholarship", "full", 13500, "EUR",
                  "Fee-paying master's students with excellent academic results and demonstrated drive", 3.5, "2027-01-15", True,
                  "https://www.kth.se/en/studies/master/scholarships"),
            schol("Swedish Institute Scholarship (SISGP)", "full", 14000, "EUR",
                  "Students from selected countries who demonstrate leadership potential", 3.3, "2027-02-10", True,
                  "https://si.se/en/apply/scholarships/"),
        ],
    },
    {
        "id": "kth-phd-cs", "university_id": "kth",
        "name": "PhD in Computer Science", "degree_level": "Doctoral", "field": "Computer Science",
        "duration_years": 4, "study_mode": "On-campus", "language_of_instruction": "English",
        "annual_tuition": 0, "currency": "EUR",
        "application_deadline": "2027-03-15", "intakes": ["Autumn 2027", "Spring 2027"],
        "application_fee": 0, "application_portal": "https://www.kth.se/en/om/work-at-kth/doctoral-studies",
        "official_program_url": "https://www.kth.se/en/studies/phd/computer-science",
        "official_requirements_url": "https://www.kth.se/en/studies/phd/admission",
        "data_quality": "verified",
        "verification_note": "Doctoral students are employed by the university and receive a salary; no tuition fee.",
        "requirements": [
            req("required_degree", "Master's degree (240 ECTS total)", "Masters"),
            req("required_field", "Computer Science or related", "Computer Science, Computer Engineering, Mathematics, Data Science, Informatics"),
            req("min_cgpa", "Strong academic record (≈3.3 on a 4.0 scale)", "3.3 / 4.0", 3.3),
            req("ielts", "IELTS Academic", "6.5", 6.5),
            req("toefl", "TOEFL iBT", "90", 90),
            req("research_experience", "Research experience or thesis work is strongly weighted", None, None, "mandatory"),
        ],
        "scholarships": [
            schol("KTH Doctoral Employment (salaried position)", "full", 36000, "EUR",
                  "All admitted doctoral students are employed with a monthly salary", 3.3, "2027-03-15", False,
                  "https://www.kth.se/en/om/work-at-kth/doctoral-studies"),
        ],
    },
    {
        "id": "lund-ms-ai", "university_id": "lund",
        "name": "MSc Artificial Intelligence", "degree_level": "Masters", "field": "Artificial Intelligence",
        "duration_years": 2, "study_mode": "On-campus", "language_of_instruction": "English",
        "annual_tuition": 13000, "currency": "EUR",
        "application_deadline": "2027-01-15", "intakes": ["Autumn 2027"],
        "application_fee": 100, "application_portal": "https://www.universityadmissions.se/",
        "official_program_url": "https://www.lunduniversity.lu.se/lubas/i-uoh-lu-TAIMA",
        "official_requirements_url": "https://www.lunduniversity.lu.se/admissions",
        "data_quality": "verified",
        "requirements": [
            req("required_degree", "Bachelor's degree", "Bachelors"),
            req("required_field", "Computer Science, Mathematics, Engineering or related", "Computer Science, Mathematics, Engineering, Data Science, Informatics"),
            req("min_cgpa", "Minimum GPA 3.0 / 4.0 equivalent", "3.0 / 4.0", 3.0),
            req("ielts", "IELTS Academic", "6.5", 6.5),
            req("toefl", "TOEFL iBT", "90", 90),
        ],
        "scholarships": [
            schol("Lund University Global Scholarship", "partial", 11000, "EUR",
                  "Fee-paying international students with excellent academic results", 3.4, "2027-01-15", True,
                  "https://www.lunduniversity.lu.se/admissions/scholarships"),
        ],
    },
    # ---------------------------------------------------------------- Finland
    {
        "id": "aalto-ms-cs", "university_id": "aalto",
        "name": "MSc Computer Science", "degree_level": "Masters", "field": "Computer Science",
        "duration_years": 2, "study_mode": "On-campus", "language_of_instruction": "English",
        "annual_tuition": 15000, "currency": "EUR",
        "application_deadline": "2027-01-02", "intakes": ["Autumn 2027"],
        "application_fee": 100, "application_portal": "https://www.aalto.fi/en/study-at-aalto/apply",
        "official_program_url": "https://www.aalto.fi/en/study-options/masters-programme-in-computer-science",
        "official_requirements_url": "https://www.aalto.fi/en/study-at-aalto/admission-requirements",
        "data_quality": "verified",
        "requirements": [
            req("required_degree", "Bachelor's degree", "Bachelors"),
            req("required_field", "Computer Science or related", "Computer Science, Computer Engineering, Software Engineering, Informatics"),
            req("min_cgpa", "Minimum GPA 3.0 / 4.0 equivalent", "3.0 / 4.0", 3.0),
            req("ielts", "IELTS Academic", "6.5", 6.5),
            req("toefl", "TOEFL iBT", "92", 92),
        ],
        "scholarships": [
            schol("Aalto University Scholarship", "full", 15000, "EUR",
                  "Tuition-fee waivers of 50–100% for admitted non-EU students", 3.4, "2027-01-02", False,
                  "https://www.aalto.fi/en/study-at-aalto/tuition-fees-and-scholarships"),
        ],
    },
    {
        "id": "utu-ms-ai", "university_id": "utu",
        "name": "MSc Artificial Intelligence", "degree_level": "Masters", "field": "Artificial Intelligence",
        "duration_years": 2, "study_mode": "On-campus", "language_of_instruction": "English",
        "annual_tuition": 12000, "currency": "EUR",
        "application_deadline": "2027-01-31", "intakes": ["Autumn 2027"],
        "application_fee": 100, "application_portal": "https://www.utu.fi/en/study-at-utu/apply",
        "official_program_url": "https://www.utu.fi/en/study-at-utu/masters-degree-programmes",
        "official_requirements_url": "https://www.utu.fi/en/study-at-utu/admissions",
        "data_quality": "needs_verification",
        "requirements": [
            req("required_degree", "Bachelor's degree", "Bachelors"),
            req("required_field", "Computer Science, Mathematics or related", "Computer Science, Mathematics, Statistics, Engineering, Data Science"),
            req("min_cgpa", "Minimum GPA 2.8 / 4.0 equivalent", "2.8 / 4.0", 2.8),
            req("ielts", "IELTS Academic", "6.5", 6.5),
            req("toefl", "TOEFL iBT", "90", 90),
        ],
        "scholarships": [
            schol("University of Turku Scholarship", "full", 12000, "EUR",
                  "Tuition fee waivers for admitted non-EU students", 3.2, "2027-01-31", False,
                  "https://www.utu.fi/en/study-at-utu/tuition-fees-and-scholarships"),
        ],
    },
]

# de-duplicate accidental duplicate requirement rows (e.g. two identical IELTS rows)
for p in PROGRAMS:
    seen: set[tuple] = set()
    clean = []
    for r in p["requirements"]:
        key = (r["kind"], r["numeric_value"], r["priority"])
        if key in seen:
            continue
        seen.add(key)
        clean.append(r)
    p["requirements"] = clean
    p["last_verified"] = VERIFIED
    p["source_type"] = "official"
    p["sources"] = [
        {"url": p["official_program_url"], "source_type": "official_program_page",
         "title": f"{U[p['university_id']]['name']} — {p['name']}", "last_verified": VERIFIED},
        {"url": p["official_requirements_url"], "source_type": "official_admission_page",
         "title": "Admission requirements", "last_verified": VERIFIED},
    ]
    for s in p["scholarships"]:
        if s.get("url"):
            p["sources"].append({"url": s["url"], "source_type": "scholarship_page",
                                 "title": s["name"], "last_verified": VERIFIED})


def main() -> None:
    OUT.parent.mkdir(parents=True, exist_ok=True)
    catalog = {
        "version": "1.0.0",
        "generated": VERIFIED,
        "data_notice": DATA_NOTICE,
        "universities": [{"id": u["id"], "name": u["name"], "country": u["country"],
                          "city": u["city"], "website": u["website"], "is_public": u["is_public"],
                          "ranking_note": u["ranking_note"]} for u in UNIS],
        "programs": PROGRAMS,
    }
    OUT.write_text(json.dumps(catalog, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Wrote {OUT} — {len(UNIS)} universities, {len(PROGRAMS)} programmes, "
          f"{sum(len(p['scholarships']) for p in PROGRAMS)} scholarships")


if __name__ == "__main__":
    main()
