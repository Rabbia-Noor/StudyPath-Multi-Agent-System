# StudyPath — Module Ownership (four members, equal weight)

Each member owns a **complete vertical slice**: database tables → service logic →
MCP tools → API endpoints → tests → documentation. Nobody owns "integration";
all four do it.

Members **2 + 3 together form Agent 1**. Member **4 owns Agent 2**. Member **1**
owns the platform and student management.

---

## Member 1 — Student Management & Profile Module

**Final output:** a complete student management system.

### Owns

| Layer | Files |
|---|---|
| DB | `users`, `student_profiles`, `student_preferences` (`app/db/models.py`) |
| Service | `app/services/users.py`, `app/services/security.py` |
| API | `app/api/routers/auth.py`, `app/api/deps.py` |
| Frontend | `app/frontend/streamlit_app.py` (shell, auth screen, nav), `views/profile_view.py`, `views/settings_view.py`, `views/dashboard_view.py`, `theme.py` |
| Tests | `tests/test_api.py::TestHealthAndAuth`, `::TestProfile` |

### Responsibilities

- Registration, login, JWT auth, password hashing (PBKDF2, no external crypto deps)
- Four-step profile wizard: academic background → language & qualifications →
  study preferences → financial information
- Optional custom-instructions field
- Weighted profile-completion model with per-section scores and a missing-field list
- Dashboard aggregation endpoint (`GET /api/dashboard`)
- The design system: `theme.py` (full web-app CSS), sidebar nav, auth screen

### Definition of done

- `pytest tests/test_api.py -k "Profile or Auth" -q` passes
- Registration creates the profile + preference rows immediately (no null-profile states)
- Completion score cannot exceed 100 % (weights normalised by their actual total)
- Editing the profile never deletes saved programmes, documents or application progress

### Interfaces other members depend on

```python
users_svc.profile_to_dict(row)      # → dict consumed by eligibility + Agent 1
users_svc.preferences_to_dict(row)  # → dict consumed by scoring + Agent 1
```

---

## Member 2 — University Research & Discovery Module

**Final output:** a complete university research and discovery system.

### Owns

| Layer | Files |
|---|---|
| DB | `universities`, `programs`, `program_requirements`, `scholarships`, `sources` |
| Data | `data/catalog/catalog.json`, `scripts/build_catalog.py` |
| Service | `app/services/catalog.py`, `app/services/discovery.py` |
| MCP | `catalog_search`, `program_bundles`, `catalog_meta` in `app/mcp_server/server.py` |
| API | `GET /api/catalog/meta`, `/api/catalog/programs`, `/api/catalog/programs/{id}` |
| Scripts | `scripts/add_program_from_url.py` |
| Tests | `tests/test_discovery.py`, catalog tests in `tests/test_agents.py::TestMcpTools` |

### Responsibilities

- Author and maintain the verified catalogue (**programme-level** requirements, never
  university-level)
- Seed it idempotently at startup (`ensure_seeded()`)
- Provenance on every record: `official_program_url`, `official_requirements_url`,
  `last_verified`, `source_type`, `data_quality`, `verification_note`
- Wide-recall search with the soft fallback ladder (country = constraint; budget and
  intake = preferences that relax first)
- Live page extraction (`discovery.py`): Jina Reader when configured, otherwise HTTP
  fetch + heuristics; **everything it produces is `needs_verification`**
- Never invent a field: unknown ⇒ `NULL` ⇒ UI shows "Not published"

### Definition of done

- `python scripts/build_catalog.py` regenerates the catalogue from source
- `pytest tests/test_discovery.py -q` passes (offline, no network)
- `GET /api/catalog/programs/{id}` returns program + university + requirements +
  scholarships + **sources**
- Every seeded programme has at least one source row and a non-null `last_verified`
- Deleting `data/studypath.db` and restarting re-seeds without error

### Interface Member 3 depends on

```python
catalog_svc.get_program(program_id) -> dict   # includes requirements, scholarships, sources
catalog_svc.search_programs(...)    -> list[dict]
```

**This dict shape is the contract between Member 2 and Member 3 — freeze it first.**

---

## Member 3 — Eligibility & Recommendation Module

**Final output:** a complete eligibility checking and personalised recommendation system.

### Owns

| Layer | Files |
|---|---|
| DB | `recommendations`, `recommendation_runs`, `saved_programs`, `excluded_programs` |
| Domain | `app/domain/eligibility.py`, `app/domain/scoring.py`, `app/domain/intent.py`, `app/domain/normalize.py` |
| MCP | `score_programs`, `persist_recommendations`, `parse_student_intent` |
| API | `app/api/routers/research.py` (`/api/research/search`, `/runs/*`, `/saved/*`, `/excluded/*`, `/recommendations/eligibility/{id}`) |
| Frontend | `views/search_view.py`, `views/recommendations_view.py`, `views/saved_view.py`, `views/compare_view.py`, `components/ui.py` |
| Tests | `tests/test_domain.py` (49 tests) |

### Responsibilities

- Rule-based eligibility engine: degree, field, CGPA (scale-normalised), English
  (IELTS **or** TOEFL), GRE/GMAT, work experience, research experience
- The three special rules: English OR-group, below-threshold-with-untaken-alternative
  is `unknown`, process requirements never block
- Transparent 5-factor scoring with a per-component `note`
- Bucket classification (`safer` / `target` / `ambitious` / `excluded`) with mandatory
  eligibility as a hard gate
- Free-text intent parsing **plus conflict detection against the saved profile**
- Snapshot persistence so catalog edits never rewrite past results
- Saved / excluded shortlist management and the comparison table

### Definition of done

- `pytest tests/test_domain.py -q` — 49/49
- `python scripts/evaluate.py` — students A–E pass
- `WEIGHTS` sum to exactly 1.0 (asserted in a test)
- `not_eligible` ⇒ `bucket == "excluded"` **and** academic component `0.0` (asserted)
- Re-running the same search returns the same programmes in the same order (asserted)
- Every recommendation row stores `requirement_snapshot` + `profile_snapshot`

### Interface Member 4 depends on

`recommendations` rows (eligibility, bucket, score, reasons, snapshots) and
`applications.requirement_snapshot`, which Member 4 turns into a checklist.

---

## Member 4 — Application Planning & Document Management Module

**Final output:** a complete application preparation and tracking system.

### Owns

| Layer | Files |
|---|---|
| DB | `applications`, `application_tasks`, `document_requirements`, `documents`, `sop_drafts`, `activity_log` |
| Service | `app/services/applications.py`, `app/services/documents.py`, `app/services/sop.py` |
| Agent | `app/agents/agent2_workflow.py` |
| MCP | all 7 tools in `app/mcp_server/server2.py` |
| API | `app/api/routers/applications.py` |
| Frontend | `views/applications_view.py`, `views/planner_view.py`, `views/documents_view.py`, `views/sop_view.py` |
| Tests | `tests/test_documents.py` (20 tests), `tests/test_agents.py::TestAgent2Pipeline`, `test_api.py::TestApplicationFlow`, `::TestSop` |

### Responsibilities

- Application lifecycle + validated status state machine (invalid jumps → 400)
- Programme-specific checklist derived from that programme's requirements
- Document upload, text extraction (PyMuPDF / python-docx), heuristic type detection,
  extracted-fact harvesting
- Gap analysis: presence + readability only, with the authenticity disclaimer
- Back-planned timeline, idempotent regeneration, gap-specific tasks
- SOP outlines and drafts using **only** student-supplied facts (placeholders for
  anything missing), edit → approve → export
- CV structural review (never invents experience)
- Next-step generation driven by checklist + tasks + deadline pressure

### Definition of done

- `pytest tests/test_documents.py -q` — 20/20
- Regenerating a plan does not duplicate tasks (asserted)
- Deleting a document reverts the matching checklist row to `missing` (asserted)
- A programme without GRE gets no GRE row; one with GRE does (asserted)
- Generated SOP contains `[placeholders]` when facts are missing and never names a
  company or award the student did not provide (asserted)
- `readiness_percent` reflects only *required* documents

---

## Shared responsibilities (all four)

| Responsibility | How it is shared |
|---|---|
| **LangGraph** | Member 1 owns the shared state contract (`app/schemas.py`); Member 2+3 co-own Agent 1's graph; Member 4 owns Agent 2's graph |
| **MCP** | Each member registers their own tools in `AGENT1_TOOLS` / `AGENT2_TOOLS` |
| **Database** | Each member designs and migrates their own tables; `app/db/models.py` is the single file but reviewed by all |
| **Testing** | Each member tests their own module; `pytest -q` must stay green before any merge |
| **Documentation** | Each member documents their module here + in docstrings |
| **Integration** | Rotating: each member runs one cross-module integration pass |

---

## Suggested build order (dependency-driven)

| Week | Milestone | Who |
|---|---|---|
| 1 | Freeze the **programme dict contract** + DB models | 2 + 3 (blocking, do first) |
| 1–2 | Auth + profile + completion | 1 |
| 2–3 | Catalog + seeding + MCP discovery tools | 2 |
| 2–3 | Eligibility engine + scoring + unit tests | 3 |
| 3–4 | Agent 1 graph + `/api/research/search` + search/recommendation views | 3 (+ 2) |
| 3–4 | Documents + extraction + Agent 2 graph | 4 |
| 4–5 | Planner, documents, SOP, applications views | 4 |
| 5 | MCP HTTP transport + A2A cards/dispatch | 1 (MCP) + 4 (A2A) |
| 5 | Evaluation matrix + demo seeding | 3 |
| 6 | Full integration, README, architecture doc, demo rehearsal | all four |

**Do not** leave integration to the end — the contract in week 1 is what prevents that.

---

## Workload check — is it actually equal?

| Member | New code (approx.) | Risk | Mitigation |
|---|---|---|---|
| 1 | ~700 lines + all CSS/UI theme | medium | biggest surface, lowest algorithmic difficulty |
| 2 | ~1,100 lines of structured data + extraction | medium | data volume is repetitive once the schema is fixed |
| 3 | ~900 lines of pure logic + 49 tests | high | hardest correctness burden; has the most tests |
| 4 | ~1,300 lines across 3 services + Agent 2 | high | most files; split documents vs SOP if behind |

Net: comparable effort. If Member 4 falls behind, hand the SOP/CV assistant to
Member 3 (their scoring work is finished earlier), keeping the module boundary intact.
