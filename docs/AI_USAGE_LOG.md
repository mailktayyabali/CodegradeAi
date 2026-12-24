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

### Entry #008 — `[Template: Copy for Next Significant AI Interaction]`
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

### Case Study #5 — Default `.local` Admin Email Passing Seed But Failing Login (`422`)
- **Date & Phase:** `Phase 1/2 Live Testing (2026-12-24)`
- **AI Tool Used:** Google Antigravity
- **Prompt Given:** Configure default `ADMIN_EMAIL` / `SMTP_FROM_EMAIL` in `.env.example`, `docker-compose.yml`, `config.py`, and the essentials seeder.
- **Flawed AI Output:**
  ```env
  ADMIN_EMAIL=admin@codegrade.local
  SMTP_FROM_EMAIL=noreply@codegrade.local
  ```
  combined with `seed_essentials()` inserting `env.admin_email` without running Pydantic `EmailStr` validation.
- **Vulnerability / Bug Analysis:** `email-validator` v2 (used by Pydantic `EmailStr` in `LoginRequest`, `UserOut`, and `PlatformSettingsUpdate`) rejects the special-use `.local` TLD. Because unit tests in `test_auth.py` used `admin@example.com` while `test_seed.py` tested `admin@codegrade.local` without submitting it to `LoginRequest`, the seeder created an admin account that could never log in (`HTTP 422`).
- **How We Detected It:** Manual browser sign-in at `http://localhost:3000/admin/login` returned `422 Unprocessable Entity`, confirmed via direct `LoginRequest` validation test.
- **Verified Fix:** Replaced `@codegrade.local` with `@codegrade.dev` across `.env.example`, `docker-compose.yml`, `config.py`, `settings.py`, `test_seed.py`, and `admin/login/page.tsx`, added `TypeAdapter(EmailStr)` validation to `seed_essentials()`, and added regression tests in `backend/tests/test_seed.py`.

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
