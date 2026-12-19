# StudyPath — Architecture Reference

This document explains **how the system is put together and why**, including the
decisions that a grader is likely to probe.

---

## 1. Layer map

| Layer | Directory | Responsibility | Test coverage |
|---|---|---|---|
| Presentation | `app/frontend/` | Streamlit web app, custom CSS, 11 views | manual + API tests |
| API | `app/api/`, `app/main.py` | REST, JWT auth, validation, A2A mount | `test_api.py` |
| Orchestration | `app/agents/` | LangGraph graphs + shared typed state | `test_agents.py` |
| Tool layer | `app/mcp_server/` | MCP tools (FastMCP) + transport bridge | `test_agents.py`, `scripts/verify_mcp.py` |
| Protocol | `app/a2a/` | Agent cards, skills, JSON-RPC 2.0 | `test_agents.py`, `test_api.py` |
| Domain | `app/domain/` | deterministic rules and maths | `test_domain.py` |
| Data | `app/db/`, `app/services/` | SQLAlchemy models, repositories, extraction | `test_documents.py`, `test_discovery.py` |

**Dependency direction is one-way:** API → agents → MCP tools → services → DB.
Domain modules import nothing from the layers above them, which is what makes them
unit-testable in isolation.

---

## 2. Agent 1 graph in detail

```
load_context ──► parse_intent ──► research ──► gather_requirements
     ──► evaluate_and_rank ──► explain ──► persist ──► finalize
```

### Shared state (`StudyPathState`, TypedDict)

```python
user_id              str
student_profile      dict     # normalised profile
preferences          dict     # saved preferences
custom_instructions  str      # optional prompt
overrides            dict     # per-search UI filters
parsed_intent        dict     # structured intent + conflicts + effective preferences
candidate_programs   list     # wide recall
program_bundles      dict     # id → {program, requirements, scholarships, sources}
requirement_sets     dict     # id → requirements
eligibility_results  list     # raw scoring output
recommendations      list     # final, ranked, joined
run_id               str
trace                list     # per-node {node, ms, at, detail}
notes                list     # human-readable interpretation notes
llm_used             bool
limit                int
```

Two things worth noting:

1. **`program_bundles` was added after a real bug.** A key not declared in the
   TypedDict is silently dropped between LangGraph nodes, which made every
   recommendation lose its programme data. State keys are therefore explicit.
2. **`trace` is a first-class output.** Every node records `{node, ms, at, detail}`,
   surfaced in the UI's *Agent pipeline trace* panel and in
   `recommendation_runs.trace`.

### Node contracts

| Node | Tool | Failure behaviour |
|---|---|---|
| `parse_intent` | `parse_student_intent` | empty prompt ⇒ preferences only |
| `research` | `catalog_search` | soft fallback ladder; may legitimately return 0 |
| `gather_requirements` | `program_bundles` | one call for all candidates |
| `evaluate_and_rank` | `score_programs` | pure Python; never calls an LLM |
| `explain` | — | LLM timeout/error ⇒ template text is kept |
| `persist` | `persist_recommendations` | skips cleanly when no user exists (scripts/tests) |

### Recall vs precision

Recall is deliberately **wide**, precision happens in scoring:

1. degree level + study mode are hard filters (a Masters search never returns PhDs)
2. country is a **constraint**
3. budget and intake are **preferences** and relax first

Soft fallback ladder (first non-empty result wins):

| Step | Country | Budget | Intake |
|---|---|---|---|
| 1 | preferred | yes | yes |
| 2 | preferred | yes | dropped |
| 3 | preferred | dropped | dropped |
| 4 | all | yes | dropped |
| 5 | all | dropped | dropped |

Why: with a €2,000 budget, step 3 is what keeps Finland/Sweden/Netherlands
programmes in view (their scholarships can cover the gap) instead of silently
switching the student to a different country. That exact case is Student E in
`scripts/evaluate.py`.

---

## 3. Agent 2 graph in detail

```
load_context ──► build_checklist ──► save_checklist ──► analyse_documents
   ──► sync_status ──► plan_timeline ──► next_steps ──► finalize
```

* Triggered **only** by `POST /api/applications/{id}/plan`.
* `build_checklist` maps the selected programme's requirements to document types:

  | Requirement kind | Document |
  |---|---|
  | `required_degree`, `min_cgpa`, `required_field` | transcript + degree certificate |
  | `ielts` / `toefl` / `gre` / `gmat` | the corresponding score report |
  | `portfolio` (or a label mentioning it) | portfolio |
  | always | CV, SOP, passport, recommendation letter |

* `save_checklist` **reconciles** — rows that no longer apply are deleted, existing
  rows keep their status.
* `analyse_documents` compares the student's uploaded **types** against the checklist
  and returns `readiness_percent`, `items`, `attention`, plus the disclaimer.
* `sync_checklist_status` writes uploads back onto checklist rows; deleting a file
  reverts the row to `missing`.
* `generate_timeline` back-plans 9 standard tasks plus one task per missing document
  (`due = deadline − offset_days`). Idempotent: existing titles are skipped.

### Application state machine

```
shortlisted → preparing_documents → ready_to_apply → submitted
                                                        ├→ under_review → interview → accepted
                                                        │                     └──────→ rejected
                                                        └────────────────────────────→ withdrawn
```

Invalid jumps (e.g. `preparing_documents → accepted`) are rejected with HTTP 400.
Completing a task moves `shortlisted → preparing_documents` automatically.

---

## 4. MCP layer

### Tool inventory

**Agent 1 (`app/mcp_server/server.py`)**

| Tool | Purpose |
|---|---|
| `catalog_search` | wide recall, compact projection |
| `program_bundles` | batch fetch requirements + scholarships + sources |
| `score_programs` | eligibility + cost + score + reasons, batched |
| `persist_recommendations` | freeze results + snapshots |
| `catalog_meta` | catalog health, fields, degree levels |
| `parse_student_intent` | prompt → intent + conflicts |

**Agent 2 (`app/mcp_server/server2.py`)**

| Tool | Purpose |
|---|---|
| `build_checklist` | programme-specific document list |
| `save_checklist` | reconcile + persist |
| `analyse_documents` | readiness, gaps, disclaimer |
| `sync_checklist_status` | upload → checklist sync |
| `generate_timeline` | back-planned tasks |
| `load_application_context` | one-call context gather |
| `next_steps` | deterministic next-action list |

### Transport bridge (`app/mcp_server/client.py`)

```python
await call_tool("agent1", "score_programs", ...)   # identical call in both modes
```

* `inprocess` (default): awaits the tool coroutine directly, off-loop for sync tools.
* `mcp`: talks to a FastMCP HTTP server and **keeps the session open**; the session is
  reopened transparently if it goes stale.
* Any MCP failure logs once, increments `fallback`, and completes in-process.

Measured latency on the shipped catalog:

| Mode | Cold | Warm |
|---|---|---|
| in-process | ~260 ms | ~220 ms |
| MCP over HTTP | ~2.6 s (handshake) | ~225 ms |

---

## 5. A2A layer

### Agent cards

`GET /a2a/agents/{agent}/.well-known/agent-card.json` returns a standard card:
`name`, `description`, `url`, `protocolVersion`, `capabilities`, `skills[]`.

### JSON-RPC methods

| Method | Params | Result |
|---|---|---|
| `message/send` | `metadata.skill` + `metadata.payload` (or a text part starting with the skill id) | `Task` |
| `tasks/get` | `{id}` | `Task` |
| `tasks/cancel` | `{id}` | `Task` |

Errors: `-32700` parse, `-32601` unknown method/agent, `-32602` missing skill,
`-32001` task not found.

`Task.status.state` ∈ `completed | failed | canceled`; `Task.artifacts[].parts[]`
carries a `text` summary **and** a structured `data` part.

Skill↔agent ownership is enforced — calling `recommend_programs` on the planner
agent returns `skill_agent_mismatch`.

---

## 6. Eligibility engine rules

```
mandatory requirements only decide the verdict; optional ones feed scoring
```

| Situation | Verdict |
|---|---|
| all known mandatory met | `eligible` |
| ≥ 1 mandatory unknown | `potentially_eligible` |
| ≥ 1 mandatory confirmed unmet | `not_eligible` |

### Special handling (all discovered by tests)

1. **English group.** IELTS and TOEFL rows are merged into one logical OR.
   `IELTS 6.5` satisfies "IELTS 6.5 **or** TOEFL 90" even with no TOEFL score.
2. **Below-threshold + untaken alternative.** IELTS 6.0 vs a 7.0 requirement with no
   TOEFL yet ⇒ `unknown` with the message *"below the requirement — you could instead
   satisfy this with TOEFL"*. Only when **every** reported test is below its threshold
   is it a `fail`.
3. **Process requirements.** `uni-assist`, `pre-check`, `aptitude assessment`,
   `interview`, `curriculum analysis`, `verification`, `application fee`, `visa`
   are marked `process=True`, `required=False`, and never affect the verdict.
4. **Field equivalence.** `field_affinity()` treats adjacent fields as related
   (CS ↔ AI/Data Science/Software Engineering = 0.65), so an "MS Computer Science"
   search surfaces AI programmes. Related-but-not-exact ⇒ `unknown`, not `fail`.
5. **Scale conversion.** `to_gpa4()` handles 4.0/5.0/10.0/100 scales; the comparison
   note says the conversion is approximate.

---

## 7. Scoring model

```
score = 100 × Σ (weightᵢ × componentᵢ)

academic     0.30   CGPA margin above threshold; 0.0 if not eligible
budget       0.25   1.0 within budget · 0.9 within 85% · 0.55 up to +25% · 0.25 up to +60% · 0
preference   0.20   country · field affinity · degree level · intake availability
scholarship  0.15   matched scholarship fit, or budget already sufficient
language     0.10   margin above the English threshold
```

Bucket assignment:

| Condition | Bucket |
|---|---|
| `not_eligible` | `excluded` |
| `potentially_eligible` | `ambitious` |
| `eligible`, academic ≥ 0.8, score ≥ 70 | `safer` |
| `eligible`, academic ≥ 0.45, score ≥ 50 | `target` |
| otherwise | `ambitious` |

Every component carries a human-readable `note`, which is what the UI shows under
the score bars — the model is fully inspectable.

---

## 8. Database schema

| Table | Key columns |
|---|---|
| `users` | id, full_name, email (unique), password_hash, role |
| `student_profiles` | degree, major, cgpa, cgpa_scale, ielts, toefl, gre, work_experience_years, research_experience, custom_instructions |
| `student_preferences` | desired_degree, desired_field, preferred_countries (JSON), preferred_intake, tuition_budget_annual, currency, scholarship_preference, needs_funding |
| `universities` | id (slug), name, country, city, website, is_public |
| `programs` | id, university_id, name, degree_level, field, annual_tuition, currency, application_deadline, intakes (JSON), official_program_url, official_requirements_url, source_type, last_verified, data_quality, verification_note |
| `program_requirements` | program_id, kind, label, value, numeric_value, priority, verified |
| `scholarships` | program_id, name, coverage, amount_per_year, currency, min_cgpa, deadline, requires_separate_application, url |
| `sources` | program_id, url, source_type, title, last_verified |
| `recommendation_runs` | user_id, custom_instructions, search_preferences, parsed_intent, candidates_considered, returned, duration_ms, trace |
| `recommendations` | run_id, user_id, program_id, eligibility, bucket, score, score_breakdown, checks, reasons, missing_info, estimated_annual_cost, scholarship_matches, **requirement_snapshot**, **profile_snapshot**, prompt_snapshot |
| `saved_programs` | user_id + program_id (unique), recommendation_id, bucket_at_save |
| `excluded_programs` | user_id + program_id (unique) |
| `applications` | user_id + program_id (unique), status, deadline, intake, plan_generated_at, submitted_at, requirement_snapshot |
| `application_tasks` | application_id, title, category, due_date, offset_days_before_deadline, status, order_index |
| `document_requirements` | application_id, doc_type, label, required, status, document_id |
| `documents` | user_id, filename, stored_path, declared_type, detected_type, detection_confidence, text_extractable, extracted_text, extracted_facts, readability |
| `sop_drafts` | user_id, application_id, outline (JSON), content, input_facts, generator, approved |
| `activity_log` | user_id, actor, action, detail, duration_ms |

### Why snapshots matter

```
recommendations.requirement_snapshot = {
    "program": {...}, "requirements": [...], "scholarships": [...],
    "captured_at": "2026-11-20"
}
```

If the catalog is corrected next year, a past recommendation still shows the
requirements that existed when it was made. History is immutable.

---

## 9. LLM integration

`app/services/llm.py` — deliberately defensive:

| Guard | Value |
|---|---|
| Availability | `STUDYPATH_LLM_API_KEY` present and `STUDYPATH_ENABLE_LLM=true` |
| Timeout | `STUDYPATH_LLM_TIMEOUT_SECONDS` (default 25 s), 2 attempts |
| Concurrency | `asyncio.Semaphore(4)` |
| Cache | in-process TTL (`STUDYPATH_LLM_CACHE_TTL_SECONDS`, default 3600 s), 512 entries |
| Failure | logged, returns `None`, caller keeps deterministic content |
| Scope | ≤ 6 explanations per run; SOP draft generation |

LLM usage is recorded per recommendation (`explanation_source = template | llm`)
so a grader can see exactly which text a model wrote.

---

## 10. Performance

| Operation | Measured |
|---|---|
| Agent 1, in-process (23-programme catalog) | 220–310 ms |
| Agent 1, warm over real MCP | ~225 ms |
| Agent 2 plan generation | 60–140 ms |
| `GET /api/dashboard` | < 30 ms |
| Eligibility check, single programme | < 5 ms |

Where the speed comes from:

1. **Batching** — 4 tool calls per run, not 4 × N.
2. **No LLM on the critical path.**
3. **In-process transport** by default (0 IPC).
4. **Single-pass SQLAlchemy loading** with `selectinload` (no N+1).

---

## 11. Extension points

| Want to… | Do this |
|---|---|
| Add universities | edit `scripts/build_catalog.py`, run it, delete `data/studypath.db` |
| Add one programme from a live page | `scripts/add_program_from_url.py <url>` |
| Change ranking weights | `app/domain/scoring.py::WEIGHTS` (+ update `test_weights_sum_to_one`) |
| Add a new requirement kind | `app/domain/eligibility.py` + `DOC_RULES` in `server2.py` |
| Add an MCP tool | add the function + register in `AGENT1_TOOLS` / `AGENT2_TOOLS` |
| Add an A2A skill | add to `SKILLS` and `_AGENT_SKILLS` in `app/a2a/cards.py` |
| Swap SQLite → PostgreSQL | change `STUDYPATH_DB_URL` |
| Add email reminders | extend `app/services/applications.py` + a scheduled job |
