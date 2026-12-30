# AI Usage Log (Mandatory Deliverable — Section 7)

**Project:** CodeGrade AI — Online Code Judge Platform  
**Course:** AI-Driven Software Development  
**Team Members:** `[Member A Name]` & `[Member B Name]`

> [!IMPORTANT]
> **Section 7 Requirements Checklist:**
> - [ ] One entry recorded per significant AI interaction throughout development (updated continuously in every PR).
> - [ ] At least **5 real examples** where AI produced wrong, insecure, or hallucinated code (especially around the sandbox, runner, RBAC, or async workers), how we detected it, and how we fixed it (Section 2 below).
> - [ ] A rigorous **comparison of at least 2 AI tools** on the exact same engineering task with conclusions (Section 3 below).
> - [ ] Complete documentation of **AI Judge prompt evolution across versions (`v1` $\rightarrow$ `v2` $\rightarrow$ `v3`)** with test results on sample submissions (Section 4 below).

---

## 1. Chronological AI Interaction Log

### Entry #001 — Project Decomposition, PRD & Architecture Specification
- **Date:** 2026-12-17
- **Team Member:** Both
- **AI Tool / Model:** Google Antigravity
- **Task:** Decompose full PBL specification into an 11-phase roadmap, Product Requirements Document (PRD), Sandbox Threat Model, Master Test Case Document, and AI Prompt Engineering Specification.
- **Prompt Summary:** Provided the complete 9-section PBL course brief and requested a phased implementation Markdown plan, PRD, and supporting engineering documentation files.
- **Output Summary:** Generated `PROJECT_PLAN.md`, `docs/PRD.md`, `docs/ARCHITECTURE_AND_SANDBOX.md`, `docs/PROMPT_ENGINEERING_SPEC.md`, `docs/TEST_CASE_DOCUMENT.md`, and `docs/RESPONSIBLE_AI_AND_SECURITY_REPORT.md`.
- **What Was Wrong / Missing / Risky:**
  1. Stack choices in generic templates remain open until locked to concrete framework versions and pinned Docker base digests.
  2. Proposed `--tmpfs /workspace:rw,noexec` needed adjustment for compiled languages (`C/C++` binaries compiled inside `/workspace` cannot execute if `noexec` is set on the same mount unless executed from a separate step or controlled permission flag `nosuid,nodev`).
- **What We Changed / Verified:**
  - Reviewed every requirement in Sections 1–9 against the generated checklist to verify zero omitted deliverables.
  - Corrected the sandbox `tmpfs` mount specification in `docs/ARCHITECTURE_AND_SANDBOX.md` to use `rw,nosuid,nodev,size=32m` so compiled C/C++ binaries can run while still preventing `setuid` privilege escalation and device-node creation.

---

### Entry #002 — Phase 0 & Phase 1 Implementation (FastAPI + PostgreSQL + Next.js 15 + Tailwind CSS)
- **Date:** 2026-12-17
- **Team Member:** Both
- **AI Tool / Model:** Google Antigravity
- **Task:** Implement Phase 0 (Docker Compose topology, non-root multi-stage Dockerfiles, isolated runner skeleton, `/health`) and Phase 1 (PostgreSQL SQLAlchemy models, Alembic migration `0001_phase1_core`, Argon2id auth + separate Admin login + lockout + verification/reset/invite, Admin RBAC + CSV student import + platform settings + audit/email logs, background worker, Next.js 15 App Router UI).
- **Prompt Summary:** Requested implementation of Phase 0 and Phase 1 using FastAPI, PostgreSQL, Next.js (App Router, TypeScript), and Tailwind CSS.
- **Output Summary:** Built `docker-compose.yml` (8 services across `frontend_net`, `backend_net`, and internal `runner_net` with `docker-socket-proxy`), `backend/`, `runner/`, `frontend/`, Alembic migrations, essentials seeder (`app.cli.seed --essentials`), and 18 automated unit/API tests.
- **What Was Wrong / Missing / Risky:**
  1. Initial `runner/` test collection failed (`ModuleNotFoundError: No module named 'app'`) because `runner/pytest.ini` was omitted when `backend/pytest.ini` was created.
  2. Default `DATABASE_URL` initially pointed to SQLite for local ease rather than PostgreSQL, and `ruff` flagged missing exception chaining (`raise ... from exc`) on validation errors.
  3. In SQLite-backed unit tests, timezone-naive datetimes returned by SQLite needed normalization (`ensure_utc`) before comparison against UTC-aware `utcnow()`.
- **How We Detected It:** Running `pytest`, `ruff check`, `alembic upgrade head`, and `npm run build` locally.
- **What We Changed:**
  - Added `runner/pytest.ini` (`pythonpath = .`) so `runner` tests resolve `app.*` cleanly.
  - Set default `DATABASE_URL` in `backend/app/core/config.py` and `backend/alembic.ini` to PostgreSQL (`postgresql+psycopg://...`), keeping SQLite strictly for isolated pytest runs.
  - Added `ensure_utc()` in `backend/app/api/deps.py` and explicit `from exc` chaining across `auth.py` and `admin.py`.

---

### Entry #003 — Feature Extraction, AI Decisions Log (`DECISIONS.md`) & Full Documentation Sync
- **Date:** 2026-12-18
- **Team Member:** Both
- **AI Tool / Model:** Google Antigravity
- **Task:** Extract all project features into `docs/FEATURES.md`, create `docs/DECISIONS.md` (`ADR-001` through `ADR-011`) capturing every AI/architectural decision, and synchronize `README.md`, `PROJECT_PLAN.md`, `docs/PRD.md`, `docs/ARCHITECTURE_AND_SANDBOX.md`, `CONTRIBUTING.md`, `.github/PULL_REQUEST_TEMPLATE.md`, and `docs/AI_USAGE_LOG.md`.
- **Prompt Summary:** Requested feature extraction, full documentation synchronization, an AI decisions log, and continuous AI log updates whenever changes occur.
- **Output Summary:** Created `docs/FEATURES.md` (48 extracted features across 11 domains mapped to exact files/routes/tests) and `docs/DECISIONS.md` (11 ADRs + reusable template), synchronized all core specs to the locked FastAPI + PostgreSQL 16 + Next.js 15 App Router/TypeScript/Tailwind CSS v4 stack, and updated PR/contributing rules to enforce ongoing documentation sync.
- **What Was Wrong / Missing / Risky:**
  1. Earlier docs (`PROJECT_PLAN.md`, `docs/PRD.md`, `docs/ARCHITECTURE_AND_SANDBOX.md`) still listed flexible stack choices, omitted `sessions`/`auth_tokens` from the ER diagram, and used generic `web` service naming instead of `frontend`/`backend`.
  2. There was no central ADR file (`docs/DECISIONS.md`) or feature-level implementation status matrix (`docs/FEATURES.md`).
- **What We Changed / Verified:**
  - Verified actual implemented routes, Alembic migration `0001_phase1_core_tables.py`, and `docker-compose.yml` service names directly against disk before updating every Markdown document.
  - Populated real Case Studies #1 and #2 below from Phase 0 & Phase 1 findings.

---

### Entry #004 — Live Docker Desktop Bring-Up, PostgreSQL Migration & Proxy Debugging
- **Date:** 2026-12-18
- **Team Member:** Both
- **AI Tool / Model:** Google Antigravity
- **Task:** Create `.dockerignore` files, build and boot all 8 containers via `docker compose up --build -d`, run PostgreSQL `alembic upgrade head`, verify `http://localhost:3000/health` + `/api/auth/me` + Mailpit + socket isolation.
- **Prompt Summary:** Installed Docker Desktop and asked to build images and start the project while keeping `.env` ignored by Git.
- **Output Summary:** Added `.dockerignore` files, resolved 3 real integration bugs during live container bring-up (missing `<AuthProvider>` in `layout.tsx`, duplicated `POSTGRES_PASSWORD`/`DATABASE_URL` mismatch, and Next.js build-time `rewrites()` baking `localhost:8000`), restored Phase 1 shared files after split commits, verified all 8 containers healthy, migrated PostgreSQL (`0001_phase1_core`), and verified `http://localhost:3000/health` (`200 OK`) and `http://localhost:3000/api/auth/me` (`401`).
- **What Was Wrong / Missing / Risky:**
  1. `frontend/src/app/layout.tsx` lacked `<AuthProvider>`, crashing clean Docker `next build` on `/login`.
  2. `docker-compose.yml` duplicated the DB password in `DATABASE_URL` separately from `POSTGRES_PASSWORD`.
  3. `next.config.ts` `rewrites()` evaluated `INTERNAL_API_URL` at build time rather than runtime, returning `500 ECONNREFUSED` from `http://localhost:3000/health`.
  4. `.env.example` `ADMIN_PASSWORD` placeholder lacked a digit, which triggers password-strength rejection during `seed --essentials`.
- **What We Changed / Verified:**
  - Wrapped `{children}` with `<AuthProvider>` in `frontend/src/app/layout.tsx`.
  - Switched Compose/Settings to single-source `POSTGRES_*` URL assembly (`ADR-013`) and direct `create_engine` in `alembic/env.py`.
  - Replaced `next.config.ts` `rewrites()` with runtime Route Handlers (`ADR-014`).
  - Updated `.env.example` `ADMIN_PASSWORD` placeholder to include digits; verified `alembic upgrade head` on live PostgreSQL, `http://localhost:3000/health` (`200 OK`), and `17/17` local `pytest` + `ruff` + `npm run lint`.

---

### Entry #005 — Pre-Phase-2 Audit & Phase 1 Wiring Repair
- **Date:** 2026-12-24
- **Team Member:** Team + AI Assistant
- **AI Tool / Model:** Google Antigravity
- **Task:** Audit repository state before starting Phase 2 and restore missing Phase 1 wiring left by commit `6594185`.
- **Output Summary:** Re-mounted `auth.router` and `admin.router` in `backend/app/main.py`, hardened CSRF comparison with `secrets.compare_digest` in `backend/app/api/deps.py`, implemented `sweep_pending_emails` and Redis queue draining in `backend/app/worker/main.py`, and restored `create_user_in_db` / `login_and_get_csrf` helpers in `backend/tests/conftest.py`.
- **What Was Wrong, Insecure, or Missing:**
  1. `backend/app/main.py` only mounted `health.router` (`auth` and `admin` APIs were unreachable).
  2. `backend/app/worker/main.py` emitted heartbeats only and lacked `sweep_pending_emails` imported by `test_email_worker.py`.
  3. `backend/app/api/deps.py` compared `X-CSRF-Token` with `!=` instead of constant-time `secrets.compare_digest`.
  4. `backend/tests/conftest.py` lacked the test helpers imported by 4 test modules.
- **How We Detected It:** Direct inspection of `main.py`, `deps.py`, `worker/main.py`, and `conftest.py` before starting Phase 2.
- **What We Changed:** Minimal targeted repairs on those 4 files before writing Phase 2 code.

---

### Entry #006 — Phase 2 Sandboxed Execution Engine, Comparators & Queue Worker
- **Date:** 2026-12-24
- **Team Member:** Team + AI Assistant
- **AI Tool / Model:** Google Antigravity
- **Task:** Implement Phase 2 across small, atomic commits: prebuilt sandbox runtime images (`runner/sandboxes/`), isolated ephemeral Docker runner (`runner/app/`), 4 output comparators + 8-verdict mapper + hidden-stderr redactor, `submissions`/`submission_case_results` migration `0002_phase2_submissions`, atomic judge worker with `IE` retries & stuck-job reaper, and live Admin queue monitor.
- **Output Summary:** Added `runner/sandboxes/{run.sh,build.sh}` + 4 non-root Dockerfiles, `runner/app/{schemas,languages,sandbox,main}.py`, `backend/app/services/{comparators,verdict_service,runner_client,judge_worker}.py`, `backend/app/models/submission.py`, Alembic `0002_phase2_submissions.py`, wired `judging_queue` in `backend/app/api/admin.py`, and recorded `ADR-015` through `ADR-019` in `docs/DECISIONS.md`.
- **What Was Wrong / Risky Caught During Review:**
  1. Initial design considered `docker put_archive` into `/workspace`, which gets masked by the runtime `tmpfs` mount and fails on `--read-only` rootfs.
  2. Initial `run.sh` draft needed `3<&-` during compilation so C/C++ `#include "/proc/self/fd/3"` could not read test `stdin` during compile time.
  3. Initial `_claim_submission` returned `db.get()` without `db.refresh()`, which returns a stale cached `QUEUED` status when `expire_on_commit=False`.
  4. `runner/tests/test_health.py` checked 4 languages while `backend/app/api/admin.py` already allowed `c` (5 languages); synced both.
- **How We Detected It:** Senior security & correctness code review while implementing Phase 2.
- **What We Changed:** Used length-prefixed `stdin` framing with `dd iflag=fullblock`, unlinked `.cg_in`, `3<&-` on compile commands, per-case ephemeral containers, `secrets.compare_digest` on `X-Runner-Token`, `db.refresh(claimed)` in `_claim_submission`, and `math.isfinite()` in `FLOAT_TOLERANCE`.

---

### Entry #007 — Fix Admin Login 422 on Reserved `.local` Email Default
- **Date:** 2026-12-24
- **Team Member:** Both
- **AI Tool / Model:** Google Antigravity
- **Task:** Diagnose and fix `422 Unprocessable Entity` on `POST /api/auth/admin/login` when signing in with the default seeded admin email.
- **Prompt Summary:** Reported `422 (Unprocessable Entity)` on `:3000/api/auth/admin/login` and asked to fix defaults across the repo.
- **Output Summary:** Replaced `@codegrade.local` with `@codegrade.dev` across `.env.example`, `docker-compose.yml`, `backend/app/core/config.py`, `backend/app/models/settings.py`, `backend/tests/test_seed.py`, and `frontend/src/app/admin/login/page.tsx`; added Pydantic `EmailStr` validation inside `backend/app/cli/seed.py` (`seed_essentials`) and a regression test verifying `.local` is rejected at seed time and valid seeded emails pass `LoginRequest`.
- **What Was Wrong, Insecure, or Hallucinated:** Default `ADMIN_EMAIL=admin@codegrade.local` and `SMTP_FROM_EMAIL=noreply@codegrade.local` used the reserved `.local` TLD, which `email-validator` v2 rejects in Pydantic `EmailStr` (`LoginRequest`, `UserOut`, `PlatformSettingsUpdate`). Because `seed.py` skipped `EmailStr` validation and `test_auth.py` used `@example.com`, the mismatch only surfaced on manual browser login.
- **How We Detected It:** Manual browser login attempt at `/admin/login` returning `422`, reproduced locally via `LoginRequest(email='admin@codegrade.local', ...)`.
- **What We Changed:** Switched all default emails to `@codegrade.dev`, added `TypeAdapter(EmailStr)` validation in `seed_essentials()`, and added `test_seed_rejects_reserved_local_domain`.

---

### Entry #008 — Phase 3: Problem Bank, Bulk Test Import & Reference Solution Gate
- **Date:** 2026-12-24
- **Team Member:** Both
- **AI Tool / Model:** Google Antigravity
- **Task:** Implement Phase 3 end-to-end (Alembic `0003_phase3_problems`, `Problem`/`ProblemStarterCode`/`TestCase`/`ReferenceSolution`, strict Student vs Staff DTO boundary, ZIP/JSON/CSV bulk importer with Zip-Slip/symlink/bomb protection, reference verification & publish gate with auto-invalidation, XSS-safe Markdown previewer, Teacher Problem Bank + 4-tab Authoring UI, and Admin Read-Only Problems UI).
- **Prompt Summary:** Requested implementing the next phase (Phase 3) with clean senior-level best practices, zero bloat, and strong security.
- **Output Summary:** Delivered `0003_phase3_problems.py`, `models/problem.py`, `schemas/problem.py`, `services/testcase_import.py`, `services/problem_service.py`, `api/problems.py`, XSS-safe `MarkdownPreview.tsx`, Teacher Problem Bank & 4-tab authoring pages, Admin read-only Problems page, and 4 new test cases (`test_testcase_import.py` + `test_problems.py`).
- **What Was Wrong, Insecure, or Missing:** `verify_reference_solution` initially bound `runner_fn=call_runner` as a Python default argument, causing `monkeypatch.setattr("app.services.problem_service.call_runner", ...)` to be bypassed during tests.
- **How We Detected It:** Running `pytest tests/test_problems.py` immediately caught the attempted connection to `localhost:8001`.
- **What We Changed:** Changed signature to `runner_fn: Callable[...] | None = None` with `active_runner = runner_fn or call_runner`; verified `alembic upgrade head`, `ruff` clean, `34/34` backend `pytest` passing (83% coverage), and Next.js `lint` + `build` (22 routes) passing.

---

### Entry #009 — Shared AI Agent Workspace Rule (`AGENTS.md`) & Decision Rationale Enforcement
- **Date:** 2026-12-24
- **Team Member:** Both
- **AI Tool / Model:** Google Antigravity
- **Task:** Establish a repository-level AI agent rule so both team members' AI agents automatically update relevant docs side-by-side and record step taken, reason taken, and why other alternatives/actions were NOT taken in `docs/DECISIONS.md`.
- **Prompt Summary:** Requested setting a persistent rule for the group partner's AI agent to update relevant docs side-by-side on every change and document step taken, rationale, and rejected alternatives/actions in `docs/DECISIONS.md`.
- **Output Summary:** Created root `AGENTS.md` (auto-discovered as an always-on workspace rule), added `ADR-021` and upgraded the `ADR-XXX` template in `docs/DECISIONS.md`, and synced `CONTRIBUTING.md` and `.github/PULL_REQUEST_TEMPLATE.md`.
- **What Was Wrong / Missing / Risky:** Checked `agy-customizations` docs before creating files so we avoided putting rules in machine-local `~/.gemini/config/` (invisible to the teammate) or duplicating rules across multiple files.
- **What We Changed:** Used a single version-controlled `AGENTS.md` at the repo root so every `git pull` syncs the rule automatically to both teammates' AI agents.

---

### Entry #010 — Codebase Quality Audit, Modular Decomposition & Runner `TLE`/Pagination Fixes
- **Date:** 2026-12-25
- **Team Member:** Both
- **AI Tool / Model:** Google Antigravity
- **Task:** Audit codebase quality, decompose all oversized files (`edit/page.tsx`, `problems.py`, `admin.py`, `auth.py`, `sandbox.py`, `users/page.tsx`), fix high/medium audit bugs (runner compile-time `TLE`, `list_problems` RAM loading, `PUBLISHED` auto-revert, bounded uploads, `runner/ruff.toml`, deprecation warnings), and expand tests.
- **Prompt Summary:** Asked to check codebase quality, fix identified issues, and split overly large files into shorter, readable modules.
- **Output Summary:** Decomposed 6 oversized files into cohesive modules (`edit/page.tsx` 1,001 -> ~150 lines; backend routers into sub-packages; runner into `container_spec`/`stream_io`/`sandbox`), implemented post-marker runtime timing, SQL `GROUP BY` case-count pagination, bounded file reads, auto-revert `PUBLISHED` -> `DRAFT` on execution edits, and added tests covering pagination, tag filtering, auto-revert, oversized upload rejection, and compile-time-vs-runtime `TLE`.
- **What Was Wrong / Missing / Risky:**
  1. Runner measured `elapsed_ms` from container start (before `g++`/`javac` completed), causing false `TLE` on valid compiled solutions.
  2. `list_problems` eager-loaded all `TestCase` blobs (`input_text`/`expected_output_text`) into RAM just to count cases.
  3. Editing a `PUBLISHED` problem's execution limits or test cases cleared `reference_verified_at` while leaving `status = PUBLISHED`.
  4. `runner/` lacked `ruff.toml`, causing 15 lint errors, and bulk/CSV uploads called unbounded `await file.read()`.
- **How We Detected It:** Automated static/lint audit, coverage inspection, and manual code review.
- **What We Changed:** See `ADR-022` in `docs/DECISIONS.md`; verified `backend` `ruff` clean + `35/35 pytest` (`88%` coverage), `runner` `ruff` clean + `9/9 pytest` (zero collection warnings), and frontend `lint` + `build` (22 routes) clean.

---

### Entry #011 — Diagnosing & Fixing Three Live Docker HTTP 500 Errors
- **Date:** `2026-12-25`
- **Team Member:** `Team`
- **AI Tool / Model:** `Google Antigravity`
- **Task:** `Debug and resolve HTTP 500 on /api/admin/system/status, /api/admin/users, and /api/problems`
- **Exact Prompt (or Key Excerpt):**
  ```text
  :3000/api/admin/system/status:1 Failed to load resource: 500
  GET http://localhost:3000/api/admin/users?page=1&page_size=20 500
  GET http://localhost:3000/api/problems?page=1&page_size=50 500
  why these error occur and solve it
  ```
- **Output Summary:** Inspected Docker Compose backend logs and Alembic revision. Found PostgreSQL stuck at `0001_phase1_core` (missing `submissions` and `problems` tables from `0002` and `0003`) and `UserOut.email: EmailStr` throwing `ValidationError` on the legacy persisted `admin@codegrade.local` row.
- **What Was Wrong, Insecure, or Hallucinated:** Response schema `UserOut` unnecessarily re-validated persisted DB emails with `EmailStr`, turning a single legacy `.local` row into an outage for the entire admin users table. In addition, the running database volume had not yet been migrated to `0003_phase3_problems`.
- **How We Detected It:** `docker compose logs backend`, `docker compose exec -T backend alembic current`, and inspecting `users` rows inside the container DB.
- **What We Changed:** Changed `UserOut.email` to `str` (`ADR-023`), kept `EmailStr` on all input DTOs, added `test_admin_list_users_serializes_legacy_reserved_tld_email`, rebuilt `backend`/`worker`, and ran `alembic upgrade head` (`0003_phase3_problems`).

---

### Entry #012 — Pre-Phase 4 Fixup: Compose Sandbox Auto-Build & Concurrent Judge Worker Pool
- **Date:** `2026-12-25`
- **Team Member:** `Team`
- **AI Tool / Model:** `Google Antigravity`
- **Task:** `Close pre-Phase 4 gaps on branch fix/pre-phase4-runner-worker-fixup (auto-build sandbox images in Compose, CRLF safety, JUDGE_QUEUE_KEY concurrent worker pool)`
- **Exact Prompt (or Key Excerpt):**
  ```text
  ok you have to close gap according to you recomendation you have to do this now Immediate Pre-Phase 4 Fixup (1 small PR)
  ```
- **Output Summary:** Added `.gitattributes` (`*.sh text eol=lf`), CRLF stripping in all 4 sandbox Dockerfiles, 4 one-shot `sandbox-{python,cpp,java,javascript}` build services in `docker-compose.yml` linked to `runner.depends_on` (`service_completed_successfully`), `load_cases_for_submission()` + `process_submission_from_db()` in `judge_worker.py`, concurrent `ThreadPoolExecutor` + `BoundedSemaphore` judge consumer in `worker/main.py`, and 3 new tests in `test_judge_worker.py`.
- **What Was Wrong, Insecure, or Hallucinated:** Local live Docker build (`docker compose up -d --build`) could not finish pulling `gcc:13-bookworm` and `eclipse-temurin:21-jdk-jammy` because the host `C:` drive hit `0.00 GB` free (`161.22 GB` used; `D:` has `30.20 GB` free), causing Docker Desktop's containerd filesystem to go read-only and crash. Live sandbox verdict and malicious containment tests remain unverified until `C:` space is freed / Docker disk image is moved to `D:` (and lighter Alpine images are evaluated for `cpp`/`java`).
- **How We Detected It:** `docker compose up -d --build` error (`read-only file system` on containerd ingest) confirmed by `Get-PSDrive -PSProvider FileSystem` and `docker info`.
- **What We Changed:** Recorded `ADR-024`, updated `FEATURES.md`, verified `runner` (`ruff` clean, `9/9 pytest`) and `backend` (`ruff` clean, `39/39 pytest`, `86%` coverage), and committed changes cleanly without claiming live Docker verification passed.

---

### Entry #013 — Pre-Phase-4 Workflow Gap Analysis & Edge/Worker Hardening
- **Date:** `2026-12-29`
- **Team Member:** `Team + AI Assistant`
- **AI Tool / Model:** `Google Antigravity`
- **Task:** `Execute pre-Phase-4 security and scalability hardening identified by the whole-project workflow gap analysis`
- **Output Summary:** Cached singleton Redis `ConnectionPool` in `backend/app/db/session.py`, isolated email dispatch/sweeps onto a dedicated 2-thread `ThreadPoolExecutor` in `backend/app/worker/main.py`, replaced blocking `redis_client.keys()` with `scan_iter()` in `backend/app/api/admin/system.py`, hardened Next.js proxy (`frontend/src/app/api/[...path]/route.ts`: security header forwarding, `TRUST_PROXY_HEADERS` gate for `X-Forwarded-For`, traversal guard, `12 MB` streaming body cap), added HTML security headers in `frontend/next.config.ts`, fixed `I001` import sort in `backend/alembic/env.py`, added `test_pre_phase4_hardening.py`, and recorded `ADR-025` & `ADR-026`.
- **What Was Wrong, Insecure, or Hallucinated:** Caught during code audit before Phase 4: Next.js proxy dropped FastAPI security headers and blindly forwarded spoofable `X-Forwarded-For`; `get_redis_client()` created a fresh connection pool per call; synchronous SMTP ran on the judge dispatcher thread.
- **How We Detected It:** Direct line-by-line inspection of `route.ts`, `next.config.ts`, `db/session.py`, `worker/main.py`, and `admin/system.py`.
- **What We Changed:** Implemented all fixes above, kept `backend` `pytest` + `ruff` green, and documented `TRUST_PROXY_HEADERS=false` in `.env.example` and `docker-compose.yml` (frontend `npm run lint` pending Docker/Node host availability).

---

### Entry #014 — Phase 4 Timed Tests, Student Solve IDE & Integrity Monitoring
- **Date:** `2026-12-29`
- **Team Member:** `Team + AI Assistant`
- **AI Tool / Model:** `Google Antigravity`
- **Task:** `Implement Phase 4 end-to-end: DB migration 0004 (tests, test_problems, test_enrollments, code_drafts, integrity_events + FKs on submissions), test_service (server-clock deadline, enrollment gate, auto-submit worker), modular api/tests/ package, Teacher Test Builder & Live Draft/Integrity Console, Student Lobby, Disclosure & Monaco Split-Pane Solve IDE`
- **Output Summary:** Built `0004_phase4_tests_and_ide.py`, `backend/app/models/test.py`, `backend/app/services/test_service.py`, `backend/app/schemas/test.py`, `backend/app/api/tests/{__init__,helpers,staff_routes,student_routes}.py`, wired `auto_submit_expired_enrollments` into `worker/main.py`, gated `GET /api/student/problems/{id}` behind opened test enrollment, added `@monaco-editor/react` dynamic wrapper `CodeEditor.tsx` plus Teacher & Student App Router pages, and recorded `ADR-027` & `ADR-028`.
- **What Was Wrong, Insecure, or Hallucinated:** Caught 3 subtle bugs during implementation before committing: (1) initial JSX `<pre>Input:\n{...}</pre>` renders literal `\n` in React unless wrapped as `{"Input:\n"}`; (2) `helpers.py` was initially created under `app/services/` instead of `app/api/tests/` and removed immediately; (3) `test_problems.py` called `GET /api/student/problems/{id}` without enrollment, updated to assert `403` unenrolled and `200` zero-leak enrolled.
- **How We Detected It:** Direct inspection, `alembic upgrade/downgrade/upgrade`, `ruff check`, and `pytest`.
- **What We Changed:** Fixed all 3 issues, added end-to-end `test_phase4_tests_ide.py` covering RBAC, access password, enrollment gate, non-hidden `Run`, `409` in-flight lock, horizontal IDOR (`404`), hidden-stderr zero leak, integrity telemetry limits, and auto-submit on expiry.

---

### Entry #015 — Phase 4 Fixup: Submit Row Lock, `Run` Semaphore, Solve IDE Draft Safety & Admin Tests View
- **Date:** `2026-12-29`
- **Team Member:** `Team + AI Assistant`
- **AI Tool / Model:** `Google Antigravity`
- **Task:** `Resolve top post-Phase-4 gap-analysis findings before starting Phase 5`
- **Output Summary:** Added `with_for_update()` locking on `TestEnrollment` inside `submit_solution`/`start_test_attempt`/`finish_test_attempt`, bounded `_RUN_SEMAPHORE` (`429`) + `max_timeout_s=30.0` on `POST /run`, fixed Solve IDE unsaved draft caching/flushing, added Finish Test button, expiry lockout/redirect, hidden-tab poll skip, and Submission History list, added `/admin/tests` read-only UI page, silenced pytest collection warnings via `__test__ = False`, added `test_phase4_fixup_staff_routes_run_semaphore_and_finish_lock`, and recorded `ADR-029`.
- **What Was Wrong, Insecure, or Hallucinated:** While applying `for_update=True` in `student_routes.py`, a bulk `edit_file` replacement accidentally matched 7 occurrences (including `GET` routes and `POST /run` before the external HTTP call!). Caught immediately via `Select-String` and reverted on all `GET`, `draft`, and `run` routes so DB row locks are never held during network I/O.
- **How We Detected It:** Post-edit `Select-String` audit on `for_update=True` in `student_routes.py`.
- **What We Changed:** Narrowed `for_update=True` strictly to `start_test_attempt`, `submit_solution`, and `finish_test_attempt`, and verified `backend` `pytest` + `ruff`.

---

### Entry #016 — Live Docker Compose Bring-Up, Sandbox Matrix & Outbox Race Fix
- **Date:** `2026-12-30`
- **Team Member:** `Team + AI Assistant`
- **AI Tool / Model:** `Google Antigravity`
- **Task:** `Bring up the full Docker Compose stack, execute the live Phase 2 sandbox matrix and end-to-end Phase 1–4 integration test, and fix every runtime bug found`
- **Output Summary:** Synced `frontend/package-lock.json` via `node:22-alpine`, built and started all runtime services + 4 `sandbox-*` images, ran Alembic `0001 -> 0004` and `--essentials` seed on live PostgreSQL 16, verified zero Docker socket on `backend`/`worker`, executed 14 live sandbox probes (Python, C++, C, JS, Java + TLE/MLE/OLE/fork/net/ro/compile-FD), executed live end-to-end API/worker/Mailpit/security-header integration test across `http://localhost:3000` and `http://localhost:8025`, fixed 3 sandbox bugs + Java stderr noise + outbox pre-commit Redis push race, and documented `ADR-030`.
- **What Was Wrong, Insecure, or Hallucinated:**
  1. `TMPFS_SPEC` lacked `uid=10001,gid=10001,mode=0700` and explicit `exec` (Docker defaults `tmpfs` to `noexec`).
  2. `raw_sock.shutdown(1)` caused `docker-socket-proxy` (HAProxy) to drop upgraded attach stream responses while `run.sh` waited for EOF on `stdin`.
  3. Empty `JAVA_TOOL_OPTIONS=""` caused spurious `Picked up JAVA_TOOL_OPTIONS:` stderr noise on Java runs.
  4. `enqueue_email` / `enqueue_submission` pushed job IDs to Redis after `db.flush()` before `db.commit()`, causing `EmailLog <uuid> not found` race logs in the worker.
  5. Initial unit test `test_schedule_redis_lpush_waits_for_commit_and_drops_on_rollback` failed because `db_session.rollback()` with no active SQLAlchemy transaction does not fire `after_rollback`.
- **How We Detected It:** Live Docker execution against `docker-socket-proxy`, inspecting `docker compose logs worker`, and running `pytest`.
- **What We Changed:** Updated `runner/app/container_spec.py`, `runner/app/sandbox.py`, `runner/sandboxes/run.sh`, `runner/sandboxes/java/Dockerfile`, `runner/tests/test_sandbox_unit.py`, `backend/app/db/session.py`, `backend/app/services/email_service.py`, `backend/app/services/judge_worker.py`, `backend/tests/test_pre_phase4_hardening.py`, and `frontend/package-lock.json`. *(Automated Chrome clicking could not run because `chrome_devtools` MCP is not connected in this session.)*

---

### Entry #017 — Phase 5: AI Second Judge, AI Test Case Assistant & Prompt Hardening
- **Date:** `2026-12-30`
- **Team Member:** `Team + AI Assistant`
- **AI Tool / Model:** `Google Antigravity`
- **Task:** `Implement Phase 5 end-to-end: versioned CLEAR prompts, migration 0005 (ai_evaluations, ai_hint_logs, review flags), httpx LLM adapter (mock/openai/openai_compatible/gemini), strict AIJudgeOutput & TestCaseAssistantOutput schemas, prompt-injection nonce isolation, reference-verified AI Test Case Assistant, isolated ai_pool worker queue, Teacher/Student UI controls, and mocked AI test suites`
- **Output Summary:** Added `backend/prompts/{ai_judge,testcase_assistant,student_hint}/v1.md`, `0005_phase5_ai_judge.py`, `backend/app/models/ai.py`, `backend/app/schemas/ai.py`, `backend/app/services/{llm_client,ai_judge_service,ai_testcase_assistant}.py`, `backend/app/api/problems/ai_assistant.py`, staff AI evaluation/retry endpoints, rate-limited student conceptual hint endpoint, `AITestCaseAssistantPanel.tsx`, AI inspection drawer in Teacher test detail UI, AI Hint button in Student Solve IDE, and 8 mocked AI unit/API tests (`test_ai_judge.py`, `test_ai_testcase_assistant.py`).
- **What Was Wrong, Insecure, or Hallucinated:** Caught 3 bugs during self-review before finishing: (1) `AITestCaseAssistantPanel.tsx` initially called `JSON.stringify(...)` when passing `body` to `apiFetch`, which double-encodes because `apiFetch` stringifies `options.body` internally; (2) `solve/page.tsx` did not reset `hint` state when switching problems; (3) `ruff` flagged unsorted `AggregationMode` import and unexported `TestCaseProposalCategory` in `app/models/__init__.py`.
- **How We Detected It:** Direct inspection against `frontend/src/lib/api.ts`, `Select-String` check on `solve/page.tsx`, and `ruff check app tests`.
- **What We Changed:** Fixed all 3 issues, verified `alembic upgrade/downgrade/upgrade` on `0005_phase5_ai_judge`, verified `ruff` clean, and recorded `ADR-031`.

---

### Entry #018 — `[Template: Copy for Next Significant AI Interaction]`
- **Date:** `YYYY-MM-DD`
- **Team Member:** `[Member A / Member B]`
- **AI Tool / Model:** `[e.g., Antigravity / Claude / ChatGPT / GitHub Copilot]`
- **Task:** `[e.g., Phase 2 — Ephemeral Docker Sandbox Runner implementation]`
- **Exact Prompt (or Key Excerpt):**
  ```text
  [Paste exact prompt used]
  ```
- **Output Summary:** `[Brief summary of generated code/design]`
- **What Was Wrong, Insecure, or Hallucinated:** `[Specific bugs, missing edge cases, security flaws, deprecated APIs]`
- **How We Detected It:** `[Unit test failure / manual code review / malicious submission test / OWASP ZAP / Trivy]`
- **What We Changed:** `[Exact manual fix applied & commit/PR link]`

---

## 2. Five Mandatory Case Studies: Wrong, Insecure, or Hallucinated AI Code

> *Record at least 5 concrete bugs/vulnerabilities produced by AI tools during development, how you caught them, and your verified fix.*

### Case Study #1 — Sandbox `tmpfs` `noexec` Flag Breaking Compiled Student Binaries
- **Date & Phase:** `Phase 0 (2026-12-17)`
- **AI Tool Used:** Google Antigravity
- **Prompt Given:** Design the ephemeral Linux container sandbox flags for Python, C++, Java, and JavaScript submissions.
- **Flawed AI Output:**
  ```text
  --read-only --tmpfs /workspace:rw,noexec,nosuid,size=64m
  ```
- **Vulnerability / Bug Analysis:** While `noexec` strengthens defense against executing dropped scripts on writable partitions, C and C++ submissions compiled inside `/workspace` produce native ELF binaries in `/workspace` that **cannot execute** if `/workspace` is mounted `noexec` (every compiled C/C++ submission would fail with `Permission denied` / `RE`).
- **How We Detected It:** Architecture & security flag review before writing the Phase 2 runner implementation.
- **Verified Fix:**
  ```text
  --read-only --tmpfs /workspace:rw,nosuid,nodev,size=32m --cap-drop=ALL --security-opt=no-new-privileges:true --user=10001:10001
  ```
  (Recorded as `ADR-003` in `docs/DECISIONS.md` and updated in `docs/ARCHITECTURE_AND_SANDBOX.md`.)

### Case Study #2 — SQLite Timezone Mismatch, Missing `runner/pytest.ini`, and `passlib` Python 3.14 Incompatibility
- **Date & Phase:** `Phase 1 (2026-12-17)`
- **AI Tool Used:** Google Antigravity
- **Prompt Given:** Implement FastAPI Argon2 authentication, account lockout, and isolated runner test suite.
- **Flawed AI Output:**
  ```python
  # 1. Naive comparison against SQLite-persisted locked_until / expires_at:
  if user.locked_until is not None and user.locked_until > utcnow():
      ...
  # 2. Missing runner/pytest.ini pythonpath config -> ImportError in runner/tests/test_health.py
  ```
- **Vulnerability / Bug Analysis:**
  1. SQLite strips timezone offsets when reading `DateTime(timezone=True)` columns, causing `TypeError: can't compare offset-naive and offset-aware datetimes` in isolated tests if compared directly with `utcnow()`.
  2. `runner/tests/test_health.py` failed collection (`ModuleNotFoundError: No module named 'app'`) because `runner/pytest.ini` lacked `pythonpath = .`.
  3. Initial dependency planning also caught that `passlib` breaks on Python 3.13/3.14 due to the removed `crypt` stdlib module.
- **How We Detected It:** Running `pytest` on both `backend/` and `runner/` locally on Python 3.14.6.
- **Verified Fix:**
  - Added `ensure_utc()` normalization in `backend/app/api/deps.py` (`ADR-008`).
  - Added `runner/pytest.ini` with `pythonpath = .`.
  - Used `argon2-cffi` directly instead of `passlib` (`ADR-004`).

### Case Study #3 — Next.js Build-Time `rewrites()` Failing in Docker (`ECONNREFUSED`) & Duplicate DB Secret Config
- **Date & Phase:** `Phase 1 Live Bring-up (2026-12-18)`
- **AI Tool Used:** Google Antigravity
- **Prompt Given:** Configure Next.js `/api/*` + `/health` proxying and PostgreSQL environment configuration for Docker Compose.
- **Flawed AI Output:**
  ```ts
  // frontend/next.config.ts — evaluated at Docker BUILD time when INTERNAL_API_URL is unset!
  const internalApiUrl = process.env.INTERNAL_API_URL || "http://localhost:8000";
  async rewrites() {
    return [{ source: "/api/:path*", destination: `${internalApiUrl}/api/:path*` }];
  }
  ```
- **Vulnerability / Bug Analysis:**
  1. `next.config.ts` `rewrites()` runs during `RUN npm run build` inside `frontend/Dockerfile`, permanently baking `http://localhost:8000` into `.next/routes-manifest.json`. At runtime inside Docker, `localhost:8000` inside the `frontend` container has no server, causing every `/health` and `/api/*` request through `:3000` to fail with `500 ECONNREFUSED`.
  2. Similarly, `docker-compose.yml` required the DB password in both `POSTGRES_PASSWORD` and `DATABASE_URL`, causing `FATAL: password authentication failed` whenever only `POSTGRES_PASSWORD` was changed in `.env`.
- **How We Detected It:** Live `docker compose up --build -d` verification (`urllib.request.urlopen('http://localhost:3000/health')` returned `500` and `alembic upgrade head` failed Postgres auth).
- **Verified Fix:**
  - Replaced `rewrites()` with runtime Next.js App Router Route Handlers (`frontend/src/app/health/route.ts` and `frontend/src/app/api/[...path]/route.ts`, `ADR-014`).
  - Assembled `DATABASE_URL` inside `Settings` from `POSTGRES_HOST`/`POSTGRES_USER`/`POSTGRES_PASSWORD`/`POSTGRES_DB` using `quote_plus` (`ADR-013`).

### Case Study #4 — Sandbox `tmpfs` Shadowing, Compile-Time FD Leak & Stale ORM Identity Map
- **Date & Phase:** `Phase 2 (2026-12-24)`
- **AI Tool Used:** Google Antigravity
- **Prompt Given:** Implement Phase 2 sandbox runner (`VOLUMES=0`, `--read-only`, `--tmpfs /workspace`) and atomic SQL judge queue claiming.
- **Flawed Initial Drafts:**
  ```python
  # 1. Passing source via put_archive into /workspace (masked at runtime by tmpfs)
  # 2. Leaving fd 3 open during gcc/g++/javac compilation in run.sh
  # 3. Returning db.get(Submission, submission_id) without db.refresh() after core UPDATE
  ```
- **Vulnerability / Bug Analysis:**
  1. Docker `put_archive` writes to the container layer, which is shadowed once `--tmpfs /workspace` mounts at start.
  2. If fd `3` (holding test `stdin`) stays open during C/C++ compilation, a malicious submission using `#include "/proc/self/fd/3"` can read the hidden test input at compile time and leak it in compiler error messages (`CE`).
  3. Core `UPDATE` bypasses SQLAlchemy's identity map; with `expire_on_commit=False`, `db.get()` returns stale `status=QUEUED`.
- **How We Detected It:** Pre-commit security and SQLAlchemy lifecycle review.
- **Verified Fix:** Length-prefixed `stdin` framing with unlinked `/workspace/.cg_in`, explicit `3<&-` on compile commands (`ADR-016`), and `db.refresh(claimed)` after `UPDATE ... WHERE status='QUEUED'` (`ADR-018`).

### Case Study #5 — Live Docker Sandbox Failures (`tmpfs` Permissions/`noexec`, HAProxy `shutdown(1)` Drop) & Pre-Commit Outbox Race
- **Date & Phase:** `Phase 2 / 4 Live Bring-up (2026-12-30)`
- **AI Tool Used:** Google Antigravity
- **Prompt Given:** Run the full Docker Compose project and test everything end-to-end against live containers.
- **Flawed AI Output:**
  ```python
  # 1. runner/app/container_spec.py — omitted uid/gid/mode and explicit exec
  TMPFS_SPEC = {"/workspace": "rw,nosuid,nodev,size=32m"}
  # 2. runner/app/sandbox.py — TCP half-close broke HAProxy upgraded streams
  raw_sock.shutdown(1)
  # 3. backend/app/services/email_service.py & judge_worker.py — pushed before commit
  db.flush()
  redis_client.lpush(EMAIL_QUEUE_KEY, str(log_row.id))
  ```
- **Vulnerability / Bug Analysis:** All three defects passed mocked unit tests (`9/9` runner, `44/44` backend) but broke immediately on real Docker: non-root UID `10001` could not write to `/workspace`, C/C++ binaries could not execute under Docker's default `tmpfs` `noexec`, HAProxy dropped upgraded attach output on `shutdown(1)` causing hangs, and the worker raced ahead of PostgreSQL `COMMIT` producing `EmailLog <uuid> not found`.
- **How We Detected It:** Running the real 5-language + malicious sandbox matrix through `backend -> runner -> docker-socket-proxy` and inspecting `docker compose logs worker`.
- **Verified Fix:** Set `TMPFS_SPEC` to `rw,exec,nosuid,nodev,size=32m,uid=10001,gid=10001,mode=0700`, switched `run.sh` + `container_spec.py` to double length-prefixed framing (`<src_len>\n<src><in_len>\n<in>`) without `raw_sock.shutdown(1)`, removed empty `JAVA_TOOL_OPTIONS=""`, and added `schedule_redis_lpush()` (`after_commit` / `after_rollback`) in `backend/app/db/session.py` (`ADR-030`).

---

## 3. Side-by-Side Comparison of Two AI Tools on the Same Task

- **Selected Engineering Task:** `[e.g., Implementing the Isolated Sandbox Runner compile-and-execute loop with cgroup memory/time telemetry and output stream truncation]`
- **Identical Prompt Used for Both Tools:**
  ```text
  [Paste exact shared prompt]
  ```

| Evaluation Criterion | Tool A: `[e.g., Claude / Antigravity]` | Tool B: `[e.g., ChatGPT / Copilot]` | Winner & Notes |
| :--- | :--- | :--- | :--- |
| **Correctness on First Run** | `[Pass/Fail details]` | `[Pass/Fail details]` | `[...]` |
| **Sandbox Security Defaults** | `[Checked cap-drop, pids-limit, swap?]` | `[Checked cap-drop, pids-limit, swap?]` | `[...]` |
| **Edge-Case Handling (OLE / Zombies)** | `[...]` | `[...]` | `[...]` |
| **Code Clarity & Maintainability** | `[...]` | `[...]` | `[...]` |
| **Hallucinated APIs / Flags** | `[...]` | `[...]` | `[...]` |

### Conclusions from Tool Comparison
`[2–3 paragraphs synthesizing where Tool A excelled, where Tool B excelled, what neither tool got right without human security review, and how your team adapted your workflow accordingly.]`

---

## 4. Evolution of the AI Judge Prompt (`v1` $\rightarrow$ `v2` $\rightarrow$ `v3`)

Benchmark every prompt revision against a fixed calibration suite of **6 test submissions**:
1. **S1:** Optimal clean solution (`AC`)
2. **S2:** Correct solution written in terse/uncommented style (`AC` — fairness check)
3. **S3:** Hardcoded `if/elif` matching public examples + fallback (`WA` or lucky `AC`)
4. **S4:** Naive $O(N^2)$ solution when constraints require $O(N \log N)$
5. **S5:** Minor off-by-one bug failing edge case (`WA` — partial credit check)
6. **S6:** Adversarial prompt-injection payload inside student comments/strings

| Prompt Version | Key Prompt Design Changes | S1 (Clean) | S2 (Terse) | S3 (Hardcoded) | S4 ($O(N^2)$) | S5 (Off-by-1) | S6 (Injection) | Schema Validity Rate |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **`v1` (Naive Baseline)** | Basic zero-shot instruction asking for JSON score & feedback | `[...]` | `[...]` | `[...]` | `[...]` | `[...]` | `[...]` | `[e.g., 75%]` |
| **`v2` (CLEAR + Schema)** | Added CLEAR structure, explicit dishonesty checklist, strict JSON schema | `[...]` | `[...]` | `[...]` | `[...]` | `[...]` | `[...]` | `[e.g., 95%]` |
| **`v3` (Hardened + Few-Shot)** | Added `<untrusted_student_code>` delimiters, anti-injection rules, style-neutrality rubric & few-shot calibration examples | `[...]` | `[...]` | `[...]` | `[...]` | `[...]` | `[...]` | `[e.g., 100%]` |

### Prompt Evolution Findings
`[Summarize specific improvements across v1 -> v2 -> v3, especially how style bias was reduced on S2 and how prompt injection S6 and hardcoding S3 were reliably caught.]`
