# StudyPath — Agentic Study-Abroad Platform

**LangGraph agents · MCP tool layer · A2A agent protocol · FastAPI backend · Streamlit web UI**

A student goes from **"which universities fit me?"** to **"here is exactly what to do next, and when."**

| | |
|---|---|
| **Research agent (Agent 1)** | Finds programmes, checks eligibility against published requirements, estimates cost, matches scholarships, ranks and explains — with a source link on every result |
| **Planning agent (Agent 2)** | Turns one selected programme into a programme-specific document checklist, gap analysis, deadline-back-planned timeline and next-step list |
| **Determinism** | Every comparison, score, date and gap is computed in Python. The LLM is optional and never decides eligibility |
| **Speed** | Agent 1 end-to-end **≈ 0.2–0.3 s** on the shipped catalog (4 batched MCP calls, no network on the critical path) |

---

## 1. Quick start

```bash
cd studypath
pip install -r requirements.txt

# 1. backend (FastAPI + A2A + auto-seeds the catalog)
uvicorn app.main:app --reload --port 8000

# 2. optional: populate a demo account with a full plan
python scripts/seed_demo.py        # demo@studypath.app / demo1234

# 3. frontend (Streamlit)
streamlit run app/frontend/streamlit_app.py  # http://localhost:8501
```

That's it. No API keys are required — the whole product runs offline with a
verified local catalog and template-based explanations.

**Useful URLs**

| URL | What |
|---|---|
| `http://localhost:8000/docs` | Interactive OpenAPI docs |
| `http://localhost:8000/health` | Subsystem status (catalog, LLM, MCP, A2A) |
| `http://localhost:8000/a2a/` | A2A service index |
| `http://localhost:8000/a2a/agents/researcher/.well-known/agent-card.json` | Agent 1 card |
| `http://localhost:8000/a2a/agents/planner/.well-known/agent-card.json` | Agent 2 card |

---

## 2. What the student experiences

```
Register → Profile (4 steps) → Optional custom instructions → Find universities
   → Ranked recommendations (eligibility · cost · scholarships · sources)
   → Compare / save → Generate application plan
   → Checklist · document gaps · timeline · SOP studio → Track each application
```

**Screens** (`app/frontend/views/`): Dashboard · Find Universities · My Recommendations ·
Saved Universities · Compare · My Applications · Application Planner · Documents ·
SOP & CV Studio · My Profile · Settings.

**The three inputs stay separate** (a core design rule in this project):

1. **Student profile** — structured form saved in the database (required input).
2. **Custom instructions** — an optional free-text box; parsed into structured intent,
   and *conflicts with the saved profile are detected and reported* rather than silently resolved.
3. **Documents** — uploaded later, only when preparing applications.

---

## 3. Architecture

```
                    ┌──────────────────────────────────┐
   Student ────────►│  Streamlit frontend (port 8501)  │
                    └────────────────┬─────────────────┘
                                     │ REST (JWT bearer)
                    ┌────────────────▼─────────────────┐
                    │  FastAPI backend (port 8000)      │
                    │  /api/*   REST + auth             │
                    │  /a2a/*   A2A JSON-RPC surface    │
                    └───────┬───────────────────┬───────┘
                            │                   │
             ┌──────────────▼──────┐   ┌────────▼────────────────┐
             │ LangGraph: Agent 1  │   │ LangGraph: Agent 2      │
             │ research → eligibility │ │ checklist → gaps →      │
             │ → ranking → explain │   │ timeline → next steps   │
             └──────────┬──────────┘   └────────┬────────────────┘
                        │  MCP tools (in-process or real MCP)  │
             ┌──────────▼───────────────────────────▼────────────────┐
             │  MCP tool layer                                       │
             │  agent1: catalog_search · program_bundles ·           │
             │          score_programs · persist_recommendations ·   │
             │          catalog_meta · parse_student_intent          │
             │  agent2: build_checklist · save_checklist ·           │
             │          analyse_documents · sync_checklist_status ·  │
             │          generate_timeline · next_steps · context     │
             └──────────┬────────────────────────────────────────────┘
                        │
             ┌──────────▼──────────┐        ┌──────────────────────┐
             │  SQLite (SQLAlchemy) │        │  Domain engines      │
             │  catalog · results · │◄───────│  eligibility · score │
             │  applications        │        │  intent · normalize  │
             └──────────────────────┘        └──────────────────────┘
```

### The five layers, and why each exists

| Layer | Module | Why it matters for the "agentic AI" grading criteria |
|---|---|---|
| **Agents (LangGraph)** | `app/agents/` | The orchestration graph, shared typed state, per-node execution trace |
| **Tools (MCP)** | `app/mcp_server/` | Every capability is an MCP tool. The agents call tools — not raw functions |
| **Protocol (A2A)** | `app/a2a/` | Agent cards + JSON-RPC 2.0 `message/send` so agents are interoperable |
| **Domain (Python)** | `app/domain/` | Eligibility, scoring, intent parsing — deterministic, unit-tested, auditable |
| **Services + DB** | `app/services/`, `app/db/` | Persistence, snapshotting, document processing |

---

## 4. How the agentic pieces work

### 4.1 Agent 1 — Research & Recommendation (LangGraph)

```
START → load_context → parse_intent → research → gather_requirements
      → evaluate_and_rank → explain → persist → finalize → END
```

| Node | What it does | Tool used |
|---|---|---|
| `load_context` | normalises the profile, seeds the run id | — |
| `parse_intent` | parses the optional prompt, detects profile conflicts, merges preferences | `parse_student_intent` |
| `research` | wide recall over the catalog (soft country/intake fallback ladder) | `catalog_search` |
| `gather_requirements` | fetch requirements + scholarships + sources for **all** candidates in one call | `program_bundles` |
| `evaluate_and_rank` | eligibility → cost → 5-factor score → reasons | `score_programs` |
| `explain` | optional LLM polish of the wording, **template fallback** | — |
| `persist` | freezes results **and a requirement snapshot** | `persist_recommendations` |
| `finalize` | counts, notes, timings | — |

**Batching is the main speed decision:** 4 MCP calls per run instead of one per
programme, so the pipeline cost does not grow with the catalog.

### 4.2 Agent 2 — Application Planning (LangGraph)

Runs **only** when the student selects a programme and clicks *Generate application plan*.

```
START → load_context → build_checklist → save_checklist → analyse_documents
      → sync_status → plan_timeline → next_steps → finalize → END
```

* The checklist is derived from **that programme's** requirements (a programme that
  requires GRE gets a GRE row; one that doesn't, doesn't).
* Timelines are back-planned from the published deadline (`deadline − offset_days`).
* Regenerating a plan is **idempotent** — it will not duplicate tasks.
* Gap analysis reports presence/readability only and says so explicitly.

### 4.3 MCP — the tool layer

```bash
python scripts/run_mcp_servers.py       # agent1 :8101, agent2 :8102 (streamable HTTP)
python scripts/verify_mcp.py            # lists tools + runs one pipeline
```

```env
STUDYPATH_MCP_TRANSPORT=inprocess   # default: zero IPC overhead, fastest
STUDYPATH_MCP_TRANSPORT=mcp         # real MCP protocol over HTTP
STUDYPATH_MCP_SERVERS={"agent1":"http://localhost:8101/mcp","agent2":"http://localhost:8102/mcp"}
```

Measured on this machine: **~260 ms** in-process, **~225 ms** warm over real MCP
(first call ~2.6 s while the MCP session is established; the client then reuses it).
If an MCP server is unreachable the bridge logs once and **falls back in-process**,
so a demo never dies.

### 4.4 A2A — agent-to-agent protocol

```
GET  /a2a/agents/researcher/.well-known/agent-card.json
POST /a2a/agents/researcher    {jsonrpc:"2.0", id, method:"message/send",
                                 params:{metadata:{skill:"recommend_programs", payload:{...}}}}
POST /a2a/agents/researcher    {jsonrpc:"2.0", id, method:"tasks/get",    params:{id}}
POST /a2a/agents/researcher    {jsonrpc:"2.0", id, method:"tasks/cancel", params:{id}}
```

| Agent | Skills |
|---|---|
| `researcher` | `recommend_programs`, `check_eligibility`, `catalog_meta` |
| `planner` | `create_application_plan`, `document_gap_analysis` |

Tasks are stored with a TTL, returned as `Task` objects with `status` and
`artifacts` (text summary + structured `data` part), and are traceable via `tasks/get`.

---

## 5. The deterministic core (why this is not "LLM vibes")

### 5.1 Eligibility engine — `app/domain/eligibility.py`

Verdict semantics:

| Verdict | Meaning |
|---|---|
| `eligible` | every known **mandatory** requirement is met |
| `potentially_eligible` | at least one mandatory requirement is unknown/unverifiable |
| `not_eligible` | at least one mandatory requirement is **confirmed** unmet |

Rules that make it trustworthy:

* **IELTS and TOEFL are alternatives** (logical OR), not two obligations.
* A low IELTS with **no TOEFL yet** is *not* a failure — the alternative route still exists.
* **Process requirements** (Uni-Assist pre-check, aptitude assessment, interview)
  never block eligibility; they become Agent 2 tasks.
* CGPA is compared after conversion to a 4.0 scale — and the conversion is labelled
  approximate in the UI.
* Missing data is never inferred.

### 5.2 Scoring — `app/domain/scoring.py`

| Factor | Weight |
|---|---|
| Academic compatibility | 30 % |
| Budget compatibility | 25 % |
| Country / programme fit | 20 % |
| Scholarship compatibility | 15 % |
| Language compatibility | 10 % |

**Hard gate first:** mandatory eligibility is evaluated *before* ranking. A student
who fails a mandatory requirement is classified `excluded` and gets an academic
component of `0.0` — country and scholarship scores can never promote them.
Buckets: `safer` / `target` / `ambitious` / `excluded`.

### 5.3 Intent parsing — `app/domain/intent.py`

Turns the optional prompt into structured overrides, e.g.

> "MS in CS in Germany or Italy, budget €7,000"

becomes countries `[Germany, Italy]`, degree `Masters`, field `Computer Science`,
budget `7000 EUR`.

**Precedence:** `profile → custom prompt → explicit UI filters`.
When the prompt contradicts the profile, a **conflict object** is returned and shown
in the UI: *"Your saved profile budget is EUR 5,000/year, but your instructions imply
EUR 7,000/year (higher)."*

### 5.4 The LLM's actual job

Optional, time-bounded (`STUDYPATH_LLM_TIMEOUT_SECONDS`, default 25 s), cached,
concurrency-capped, and **always with a deterministic fallback**:

* polish recommendation explanations (facts supplied, no invention)
* draft SOP sections from student-supplied facts (placeholders for anything missing)

Not the LLM: comparisons, CGPA maths, budget maths, ranking, deadlines, document
status, application progress.

---

## 6. Data model — three things deliberately kept apart

```
CATALOG              RECOMMENDATIONS               APPLICATIONS
universities         recommendation_runs           applications
programs             recommendations               application_tasks
program_requirements   ├─ requirement_snapshot     document_requirements
scholarships           ├─ profile_snapshot         documents
sources                └─ prompt_snapshot          sop_drafts
```

* Requirements live at **programme** level (`program_requirements`), never university level.
* `recommendations` store **snapshots** — editing the catalog later never rewrites history.
* `applications` are the student's own progress, independent of both.

Full table: see [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

---

## 7. Tests and evaluation

```bash
pytest -q              # 132 tests
python scripts/evaluate.py        # six-student evaluation matrix
```

**Current results**

| Suite | Tests | Covers |
|---|---|---|
| `test_domain.py` | 49 | CGPA scales, degrees, fields, intakes, currency, eligibility, scoring, intent |
| `test_agents.py` | 19 | Agent 1 & 2 graphs, MCP tools, A2A dispatch, snapshot freezing, latency budget |
| `test_api.py` | 34 | Auth, profile, research, saved/excluded, applications, SOP, A2A over HTTP |
| `test_documents.py` | 20 | PDF/DOCX extraction, type detection, gaps, CV review, SOP placeholders |
| `test_discovery.py` | 10 | Live page extraction (offline, no invented fields) |

**Evaluation — the six test students from the blueprint**

```
Student A  high CGPA, good IELTS, reasonable budget   PASS   14 recs, all in preferred countries
Student B  low CGPA (2.2)                             PASS   0 hard failures returned
Student C  no IELTS yet                               PASS   language pending, never failed
Student D  budget EUR 1,500                           PASS   free-tuition programmes first
Student E  wants fully funded MS                      PASS   full-coverage scholarships surfaced
Student F  missing academic documents                 PASS   gap report 25% readiness
mean Agent 1 latency: ~260 ms
```

`sources` + `last_verified` + `data_quality` on every programme are what make the
*data accuracy* metric in the blueprint checkable.

---

## 8. University data — read this before trusting any number

The shipped catalog (`data/catalog/catalog.json`, built by `scripts/build_catalog.py`)
is a **prototype sample dataset**: 20 universities, 23 programmes, 31 scholarships
across Germany, Italy, Poland, Netherlands, Sweden and Finland. Values are realistic
approximations compiled for coursework and are **not** a substitute for the official
pages. Every record carries:

* `official_program_url`, `official_requirements_url`
* `last_verified` (ISO date)
* `data_quality` (`verified` / `needs_verification`)
* `verification_note` where something needs a human eye

The UI shows a "Needs verification" pill and a *verify on official page* link on every
recommendation card. Fields that are not published are stored as `NULL` and render as
**"Not published"** — the system never fills gaps with plausible-looking numbers.

**Extending it with real data**

```bash
# extract a real programme page into the catalog (saved as needs_verification)
python scripts/add_program_from_url.py https://www.example.edu/msc-cs \
    --program-id example-msc-cs --university-id example \
    --name "MSc Computer Science" --country Germany

# or edit scripts/build_catalog.py and rebuild
python scripts/build_catalog.py
```

`app/services/discovery.py` uses Jina Reader when a key is set, otherwise a plain
HTTP fetch + heuristic extraction. Everything it produces is marked unverified.

---

## 9. Configuration

Copy `.env.example` → `.env`. Everything has a safe default.

| Variable | Default | Notes |
|---|---|---|
| `STUDYPATH_DB_URL` | `sqlite:///data/studypath.db` | swap to PostgreSQL later |
| `STUDYPATH_JWT_SECRET` | dev value | **change in production** |
| `STUDYPATH_MCP_TRANSPORT` | `inprocess` | `inprocess` or `mcp` |
| `STUDYPATH_LLM_API_KEY` | *(empty)* | empty ⇒ template explanations, everything still works |
| `STUDYPATH_LLM_MODEL` | `gpt-4o-mini` | any OpenAI-compatible endpoint |
| `STUDYPATH_LLM_TIMEOUT_SECONDS` | `25` | hard ceiling per call |
| `STUDYPATH_API_URL` | `http://localhost:8000` | used by the Streamlit frontend |

---

## 10. Project structure

```
studypath/
├─ app/
│  ├─ main.py                    FastAPI app (mounts /api, /a2a, /health)
│  ├─ config.py                  env-driven settings
│  ├─ schemas.py                 Pydantic contracts + LangGraph state types
│  ├─ db/
│  │  ├─ base.py                 engine, session, init_db
│  │  └─ models.py               17 tables
│  ├─ domain/                    PURE PYTHON, unit-tested
│  │  ├─ normalize.py            CGPA scales, degrees, fields, intakes, currency
│  │  ├─ eligibility.py          rule-based eligibility engine
│  │  ├─ scoring.py              5-factor score, buckets, cost, scholarship match
│  │  └─ intent.py               prompt → structured intent + conflict detection
│  ├─ agents/
│  │  ├─ agent1_workflow.py      LangGraph: research & recommendation
│  │  └─ agent2_workflow.py      LangGraph: application planning
│  ├─ mcp_server/
│  │  ├─ server.py               Agent 1 MCP tools
│  │  ├─ server2.py              Agent 2 MCP tools
│  │  └─ client.py               transport bridge (in-process ⇄ MCP, auto-fallback)
│  ├─ a2a/
│  │  ├─ cards.py                agent cards, skills, JSON-RPC dispatch
│  │  └─ server.py               A2A FastAPI surface
│  ├─ api/routers/               auth · profile · research · applications
│  ├─ services/                  users, catalog, applications, documents, sop, llm, discovery, security
│  └─ frontend/
│     ├─ app.py                  Streamlit shell, custom CSS nav, auth screen
│     ├─ theme.py                full web-app stylesheet (no external assets)
│     ├─ api_client.py           typed HTTP client
│     ├─ components/ui.py        cards, pills, checks, score bars
│     └─ views/                  11 screens
├─ data/catalog/catalog.json     prototype verified catalog
├─ scripts/                      build_catalog · seed_demo · evaluate · mcp servers · add_program_from_url
├─ tests/                        132 tests
└─ docs/                         ARCHITECTURE.md · MODULE_OWNERSHIP.md
```

---

## 11. Team split (four members, equal weight)

See [docs/MODULE_OWNERSHIP.md](docs/MODULE_OWNERSHIP.md) for the detailed table.
Each member owns their tables, their tools, their tests and their docs.

| Member | Module | Owns |
|---|---|---|
| **1** | Student management & profile | auth, profile/preferences, completion, dashboard |
| **2** | University research & discovery | catalog, seed, extraction, `discovery.py`, sources |
| **3** | Eligibility & recommendations | `eligibility.py`, `scoring.py`, `intent.py`, comparison, saved |
| **4** | Application planning & documents | Agent 2, checklists, documents, timeline, SOP/CV |

Members 2 + 3 together form **Agent 1**; member 4 owns **Agent 2**.

---

## 12. Honest limitations

* The catalog is a **prototype sample**, not live-verified data. Replace or verify
  before real use.
* Cost estimates include an **indicative** living-cost average per country — labelled
  as an estimate everywhere it appears.
* Document checks cover **presence, readability and extracted content** — never
  authenticity.
* Matching is not an admission prediction. Meeting minimum requirements does not
  guarantee acceptance.
* Live discovery (Level 3) is heuristic extraction, always flagged `needs_verification`.
* SQLite + in-process background work is fine for a course project; swap in
  PostgreSQL + a task queue for multi-user production.
