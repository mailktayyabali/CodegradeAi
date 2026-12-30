# AI & Architecture Decision Log (`DECISIONS.md`)

**Project:** CodeGrade AI — Online Code Judge Platform  
**Purpose:** Central, chronological record of all significant architectural, technology, security, database, frontend, and AI-engineering decisions proposed or made with AI assistance and verified by the team.

> [!IMPORTANT]
> **Continuous Update Rule (Enforced by [AGENTS.md](file:///d:/CodegradeAi/AGENTS.md)):** Every time an AI agent or team member makes a significant architectural, library, security, database, API, UI, or workflow choice, add or supersede an `ADR-XXX` entry here documenting **what step was taken**, **why it was taken**, and **why the other alternatives/actions were NOT taken**, and update [docs/AI_USAGE_LOG.md](file:///d:/CodegradeAi/docs/AI_USAGE_LOG.md) and [docs/FEATURES.md](file:///d:/CodegradeAi/docs/FEATURES.md) side by side.

---

## Decision Index

| ID | Title | Phase | Status | Date |
| :--- | :--- | :---: | :---: | :---: |
| [ADR-001](#adr-001-locked-application--infrastructure-stack) | Locked Application & Infrastructure Stack | 0 | `ACCEPTED` | 2026-12-17 |
| [ADR-002](#adr-002-docker-socket-isolation-via-runner-service--socket-proxy) | Docker Socket Isolation via Dedicated Runner & Socket Proxy | 0 | `ACCEPTED` | 2026-12-17 |
| [ADR-003](#adr-003-sandbox-tmpfs-permissions-rw-nosuid-nodev-over-noexec) | Sandbox `tmpfs` Permissions (`nosuid,nodev` over `noexec`) | 0 | `ACCEPTED` | 2026-12-17 |
| [ADR-004](#adr-004-direct-argon2-cffi-password-hashing-over-passlib) | Direct `argon2-cffi` Password Hashing over `passlib` | 1 | `ACCEPTED` | 2026-12-17 |
| [ADR-005](#adr-005-same-origin-session-cookies--session-bound-csrf-via-nextjs-rewrites) | Same-Origin Session Cookies & Session-Bound CSRF via Next.js Rewrites | 1 | `ACCEPTED` | 2026-12-17 |
| [ADR-006](#adr-006-separate-admin-login-portal-with-cross-portal-blocking) | Separate Admin Login Portal with Cross-Portal Blocking | 1 | `ACCEPTED` | 2026-12-17 |
| [ADR-007](#adr-007-transactional-email-outbox-with-redis-queue--db-sweep-fallback) | Transactional Email Outbox with Redis Queue & DB Sweep Fallback | 1 | `ACCEPTED` | 2026-12-17 |
| [ADR-008](#adr-008-portable-guid-typedecorator--utc-normalization-for-postgres--sqlite-tests) | Portable `GUID` TypeDecorator & UTC Normalization (`ensure_utc`) | 1 | `ACCEPTED` | 2026-12-17 |
| [ADR-009](#adr-009-two-tier-idempotent-seeder---essentials-vs---demo) | Two-Tier Idempotent Seeder (`--essentials` vs `--demo`) | 1 | `ACCEPTED` | 2026-12-17 |
| [ADR-010](#adr-010-nextjs-15-standalone-docker-build--suspense-search-param-boundaries) | Next.js 15 Standalone Docker Build & `<Suspense>` Search Param Boundaries | 1 | `ACCEPTED` | 2026-12-17 |
| [ADR-011](#adr-011-mandatory-living-documentation-synchronization-policy) | Mandatory Living Documentation Synchronization Policy | 1 | `ACCEPTED` | 2026-12-18 |
| [ADR-012](#adr-012-per-service-dockerignore-for-clean-linux-build-contexts) | Per-Service `.dockerignore` for Clean Linux Build Contexts | 0–1 | `ACCEPTED` | 2026-12-18 |
| [ADR-013](#adr-013-single-source-of-truth-postgres_-assembly--direct-alembic-engine) | Single-Source-of-Truth `POSTGRES_*` Assembly & Direct Alembic Engine | 1 | `ACCEPTED` | 2026-12-18 |
| [ADR-014](#adr-014-runtime-nextjs-route-handlers-for-api-and-health-proxying) | Runtime Next.js Route Handlers for `/api/*` and `/health` Proxying | 1 | `ACCEPTED` | 2026-12-18 |
| [ADR-015](#adr-015-per-test-case-ephemeral-containers-over-single-container-per-submission) | Per-Test-Case Ephemeral Containers over Single Container per Submission | 2 | `ACCEPTED` | 2026-12-24 |
| [ADR-016](#adr-016-stdin-length-prefixed-framing-with-unlinked-fd-and-compile-fd-close) | `stdin` Length-Prefixed Framing with Unlinked FD & Compile FD Close | 2 | `ACCEPTED` | 2026-12-24 |
| [ADR-017](#adr-017-internal-runner-authentication-token-with-production-fail-closed) | Internal Runner Authentication Token with Production Fail-Closed | 2 | `ACCEPTED` | 2026-12-24 |
| [ADR-018](#adr-018-atomic-sql-claim-for-submission-judging-and-stuck-job-reaper) | Atomic SQL Claim for Submission Judging & Stuck-Job Reaper | 2 | `ACCEPTED` | 2026-12-24 |
| [ADR-019](#adr-019-strict-isfinite-guard-in-float-tolerance-comparator) | Strict `isfinite` Guard in Float-Tolerance Comparator | 2 | `ACCEPTED` | 2026-12-24 |
| [ADR-020](#adr-020-reference-verification-invalidation-zip-security-and-zero-html-markdown) | Reference Verification Invalidation, ZIP Security & Zero-HTML Markdown Preview | 3 | `ACCEPTED` | 2026-12-24 |
| [ADR-021](#adr-021-shared-repository-ai-agent-rules-via-agentsmd) | Shared Repository AI Agent Rules via `AGENTS.md` | 3 | `ACCEPTED` | 2026-12-24 |
| [ADR-022](#adr-022-modular-decomposition-post-marker-tle-timing--sql-pagination-fixes) | Modular Decomposition, Post-Marker `TLE` Timing & SQL Pagination Fixes | 2–3 | `ACCEPTED` | 2026-12-25 |
| [ADR-023](#adr-023-output-dto-email-serialization-resilience-useroutemail-str) | Output DTO Email Serialization Resilience (`UserOut.email: str`) | 1–3 | `ACCEPTED` | 2026-12-25 |
| [ADR-024](#adr-024-compose-auto-built-sandbox-images--concurrent-judge-worker-pool) | Compose Auto-Built Sandbox Images & Concurrent Judge Worker Pool | 2–3 | `ACCEPTED` | 2026-12-25 |
| [ADR-025](#adr-025-singleton-redis-pool-isolated-email-pool--non-blocking-scan) | Singleton Redis Pool, Isolated Email Pool & Non-Blocking `scan_iter` | 2–3 | `ACCEPTED` | 2026-12-29 |
| [ADR-026](#adr-026-nextjs-proxy-security-header-forwarding-xff-trust-gate--body-cap) | Next.js Proxy Security Header Forwarding, `X-Forwarded-For` Trust Gate & Body Cap | 1–4 | `ACCEPTED` | 2026-12-29 |
| [ADR-027](#adr-027-server-authoritative-exam-window-enrollment-gate--in-flight-lock) | Server-Authoritative Exam Window, Enrollment Gate & In-Flight Submission Lock | 4 | `ACCEPTED` | 2026-12-29 |
| [ADR-028](#adr-028-separate-non-persisted-public-run-vs-queued-submit--monaco-wrapper) | Separate Non-Persisted Public `Run` vs Queued `Submit` & Dynamic Monaco Wrapper | 4 | `ACCEPTED` | 2026-12-29 |
| [ADR-029](#adr-029-phase-4-concurrency-hardening-run-semaphore-and-solve-ide-draft-safety) | Phase 4 Concurrency Hardening, `Run` Semaphore & Solve IDE Draft Safety | 4 | `ACCEPTED` | 2026-12-29 |
| [ADR-030](#adr-030-live-sandbox-tmpfs-haproxy-stream-framing--post-commit-redis-outbox) | Live Sandbox `tmpfs`, HAProxy Stream Framing & Post-Commit Redis Outbox | 2, 4 | `ACCEPTED` | 2026-12-30 |
| [ADR-031](#adr-031-phase-5-ai-second-judge-prompt-isolation-and-reference-verified-test-assistant) | Phase 5 AI Second Judge, Prompt Isolation & Reference-Verified Test Assistant | 5 | `ACCEPTED` | 2026-12-30 |

---

## Decision Records

### ADR-001: Locked Application & Infrastructure Stack
- **Status:** `ACCEPTED`
- **Date:** 2026-12-17
- **Phase:** Phase 0 / Phase 1
- **Decided By:** Team + AI Assistant
- **Context:** Section 1 allows any modern web stack provided the database is real (PostgreSQL recommended), code execution is self-hosted inside Docker Compose, and the entire platform starts via `docker compose up`.
- **Options Considered:**
  1. NestJS + Prisma + Next.js
  2. FastAPI + SQLAlchemy 2.0/Alembic + Next.js 15 (App Router, TypeScript, Tailwind CSS)
- **Decision:** Lock on **FastAPI (Python 3.12 in Docker)** + **PostgreSQL 16** (`psycopg` v3 + Alembic) + **Redis 7** + **Next.js 15 (App Router, TypeScript, Tailwind CSS v4)** + **Mailpit**.
- **Rationale:** Python shares a clean runtime ecosystem across the API, background workers, isolated Docker runner, and upcoming AI judge/LangChain/schema-validation tooling, while Next.js App Router + TypeScript + Tailwind CSS provides strict typing and rapid UI delivery for Monaco split-pane and admin tables.
- **Trade-offs / Risks:** Requires keeping frontend TypeScript interfaces (`frontend/src/types/api.ts`) synchronized with backend Pydantic schemas (`backend/app/schemas/`).
- **Files Affected:** [docker-compose.yml](file:///d:/CodegradeAi/docker-compose.yml), [backend/requirements.txt](file:///d:/CodegradeAi/backend/requirements.txt), [frontend/package.json](file:///d:/CodegradeAi/frontend/package.json), [PROJECT_PLAN.md](file:///d:/CodegradeAi/PROJECT_PLAN.md).

---

### ADR-002: Docker Socket Isolation via Runner Service & Socket Proxy
- **Status:** `ACCEPTED`
- **Date:** 2026-12-17
- **Phase:** Phase 0
- **Decided By:** AI Security Design + Team Review
- **Context:** Section 3.4 explicitly forbids giving the web application access to `/var/run/docker.sock` and requires documenting any container-control risk and mitigation.
- **Options Considered:**
  1. Mount `/var/run/docker.sock` directly into `worker` or `runner`.
  2. Isolate container spawning behind a minimal `runner` service talking to `tecnativa/docker-socket-proxy` on an `internal: true` Docker network (`runner_net`).
- **Decision:** Place `docker-socket-proxy` (blocking `VOLUMES`, `NETWORKS`, `EXEC`, `PRIVILEGED`) and `runner` on an internal `runner_net`, while `backend` and `worker` have zero socket access and zero direct proxy access.
- **Rationale:** Even if `backend` suffered an RCE vulnerability, attackers cannot mount host directories or spawn privileged containers. `runner` also holds zero database credentials, zero LLM keys, and zero expected outputs.
- **Trade-offs / Risks:** Adds one lightweight container (`docker-socket-proxy`) to `docker-compose.yml`.
- **Files Affected:** [docker-compose.yml](file:///d:/CodegradeAi/docker-compose.yml), [docs/ARCHITECTURE_AND_SANDBOX.md](file:///d:/CodegradeAi/docs/ARCHITECTURE_AND_SANDBOX.md).

---

### ADR-003: Sandbox `tmpfs` Permissions (`rw,nosuid,nodev` over `noexec`)
- **Status:** `ACCEPTED`
- **Date:** 2026-12-17
- **Phase:** Phase 0 (Documentation Audit)
- **Decided By:** Team Review correcting initial AI draft
- **Context:** An initial AI architecture draft suggested mounting the writable sandbox directory with `--tmpfs /workspace:rw,noexec`.
- **Options Considered:**
  1. Keep `noexec` on `/workspace` (breaks executing compiled C/C++ binaries built in `/workspace`).
  2. Use `--read-only` root filesystem + `--tmpfs /workspace:rw,nosuid,nodev,size=32m` with non-root UID and `--cap-drop=ALL`.
- **Decision:** Use `rw,nosuid,nodev,size=32m` on `/workspace` while keeping the rest of the container root filesystem strictly `--read-only`.
- **Rationale:** Compiled languages (C/C++) must execute their compiled binary from the temporary workspace; `nosuid,nodev` still blocks `setuid` privilege escalation and device creation while bounding disk consumption to 32 MB.
- **Trade-offs / Risks:** None beyond standard non-root execution inside the ephemeral container.
- **Files Affected:** [docs/ARCHITECTURE_AND_SANDBOX.md](file:///d:/CodegradeAi/docs/ARCHITECTURE_AND_SANDBOX.md), [docs/AI_USAGE_LOG.md](file:///d:/CodegradeAi/docs/AI_USAGE_LOG.md).

---

### ADR-004: Direct `argon2-cffi` Password Hashing over `passlib`
- **Status:** `ACCEPTED`
- **Date:** 2026-12-17
- **Phase:** Phase 1
- **Decided By:** AI Implementation Plan + Team Verification
- **Context:** Password hashing must satisfy Section 3.1/4 security standards and run reliably on both Python 3.12 (Docker) and Python 3.14 (host dev/testing).
- **Options Considered:**
  1. `passlib[bcrypt]`
  2. `argon2-cffi` (`PasswordHasher` using Argon2id)
- **Decision:** Use `argon2-cffi` directly in [security.py](file:///d:/CodegradeAi/backend/app/core/security.py).
- **Rationale:** `passlib` is unmaintained and relies on the `crypt` module removed in Python 3.13/3.14, whereas `argon2-cffi` implements modern Argon2id directly and ships clean wheels across Python 3.12–3.14.
- **Trade-offs / Risks:** None.
- **Files Affected:** [backend/requirements.txt](file:///d:/CodegradeAi/backend/requirements.txt), [backend/app/core/security.py](file:///d:/CodegradeAi/backend/app/core/security.py).

---

### ADR-005: Same-Origin Session Cookies & Session-Bound CSRF via Next.js Rewrites
- **Status:** `ACCEPTED`
- **Date:** 2026-12-17
- **Phase:** Phase 1
- **Decided By:** AI Architecture + Team Review
- **Context:** Section 3.1 & 4 require secure HTTP-only sessions and CSRF protection across FastAPI (`:8000`) and Next.js (`:3000`).
- **Options Considered:**
  1. Store JWT in `localStorage` (vulnerable to XSS).
  2. Cross-origin cookies between `:3000` and `:8000` (`SameSite=None`, fragile in local HTTP).
  3. Server-side `sessions` table with SHA-256 hashed opaque tokens in HTTP-only `cg_session` cookies, proxied via Next.js `rewrites()` (`/api/*` -> `INTERNAL_API_URL`), plus per-session `X-CSRF-Token` validation on state-changing routes.
- **Decision:** Adopt Option 3.
- **Rationale:** Enables instant server-side session revocation (on logout, password reset, or admin deactivation), eliminates XSS token theft, keeps cookies same-origin in both Docker and local dev, and enforces CSRF on all authenticated mutations.
- **Trade-offs / Risks:** Requires a DB lookup per authenticated request (negligible at 50–100 concurrent users; can be cached in Redis later if needed).
- **Files Affected:** [frontend/next.config.ts](file:///d:/CodegradeAi/frontend/next.config.ts), [frontend/src/lib/api.ts](file:///d:/CodegradeAi/frontend/src/lib/api.ts), [backend/app/api/deps.py](file:///d:/CodegradeAi/backend/app/api/deps.py), [backend/app/api/auth.py](file:///d:/CodegradeAi/backend/app/api/auth.py).

---

### ADR-006: Separate Admin Login Portal with Cross-Portal Blocking
- **Status:** `ACCEPTED`
- **Date:** 2026-12-17
- **Phase:** Phase 1
- **Decided By:** Spec Mandate (Section 2) + AI Implementation
- **Context:** Section 2 requires Admin to have a separate login page from normal users and strict server-side access enforcement.
- **Options Considered:**
  1. Single `/login` endpoint redirecting by role.
  2. Separate `/admin/login` UI + `POST /api/auth/admin/login` (rejects `TEACHER`/`STUDENT` with `403` and logs `ADMIN_LOGIN_DENIED`), while `POST /api/auth/login` rejects `ADMIN` with `403`.
- **Decision:** Enforce strict cross-portal separation on both frontend routes and backend endpoints.
- **Rationale:** Prevents credential confusion, isolates admin authentication telemetry in `audit_logs`, and guarantees `TEACHER`/`STUDENT` accounts cannot authenticate on the admin endpoint even via direct API calls.
- **Trade-offs / Risks:** Admins must bookmark `/admin/login`.
- **Files Affected:** [backend/app/api/auth.py](file:///d:/CodegradeAi/backend/app/api/auth.py), [frontend/src/app/admin/login/page.tsx](file:///d:/CodegradeAi/frontend/src/app/admin/login/page.tsx), [frontend/src/app/login/page.tsx](file:///d:/CodegradeAi/frontend/src/app/login/page.tsx).

---

### ADR-007: Transactional Email Outbox with Redis Queue & DB Sweep Fallback
- **Status:** `ACCEPTED`
- **Date:** 2026-12-17
- **Phase:** Phase 1
- **Decided By:** AI Architecture + Team Review
- **Context:** Section 3.7 states emails must send in the background with retries, never block user actions, and maintain a delivery log.
- **Options Considered:**
  1. Fire-and-forget FastAPI `BackgroundTasks` (lost on container restart, no persistent retry log).
  2. Persistent `email_logs` table acting as an outbox, paired with best-effort Redis `LPUSH` notification and a periodic DB sweep in `worker`.
- **Decision:** Use the persistent `email_logs` outbox + Redis `BLPOP` + 10-second DB sweep (`sweep_pending_emails`).
- **Rationale:** Guarantees emails survive Redis/worker restarts, records every delivery error and attempt count for the Admin Email Logs UI, supports manual admin retry, and supports clean unit testing via an `EmailTransport` protocol (`SmtpTransport` vs `FakeEmailTransport`).
- **Trade-offs / Risks:** Slight DB polling overhead every 10s when idle (1 indexed query).
- **Files Affected:** [backend/app/models/email_log.py](file:///d:/CodegradeAi/backend/app/models/email_log.py), [backend/app/services/email_service.py](file:///d:/CodegradeAi/backend/app/services/email_service.py), [backend/app/worker/main.py](file:///d:/CodegradeAi/backend/app/worker/main.py).

---

### ADR-008: Portable `GUID` TypeDecorator & UTC Normalization (`ensure_utc`)
- **Status:** `ACCEPTED`
- **Date:** 2026-12-17
- **Phase:** Phase 1
- **Decided By:** AI Implementation + Test Verification
- **Context:** Production runs on **PostgreSQL 16** (native `UUID` columns), while fast isolated `pytest` suites run in-process on SQLite without requiring a live Postgres server on the host.
- **Options Considered:**
  1. Require live PostgreSQL for all unit tests.
  2. Use a SQLAlchemy `GUID` `TypeDecorator` (native PostgreSQL `UUID` on Postgres, `CHAR(36)` on SQLite) and normalize naive SQLite datetimes with `ensure_utc()`.
- **Decision:** Use `GUID` in [base.py](file:///d:/CodegradeAi/backend/app/db/base.py) and `ensure_utc()` in [deps.py](file:///d:/CodegradeAi/backend/app/api/deps.py), while keeping default `DATABASE_URL` in config/Alembic pointed at PostgreSQL.
- **Rationale:** Enables 100% deterministic CI/local unit testing in milliseconds while preserving native PostgreSQL `UUID` performance and types in Docker/production.
- **Trade-offs / Risks:** Integration tests against real PostgreSQL should still run in Docker/CI to catch Postgres-specific SQL differences.
- **Files Affected:** [backend/app/db/base.py](file:///d:/CodegradeAi/backend/app/db/base.py), [backend/app/api/deps.py](file:///d:/CodegradeAi/backend/app/api/deps.py), [backend/app/core/config.py](file:///d:/CodegradeAi/backend/app/core/config.py).

---

### ADR-009: Two-Tier Idempotent Seeder (`--essentials` vs `--demo`)
- **Status:** `ACCEPTED`
- **Date:** 2026-12-17
- **Phase:** Phase 1 (Demo tier scheduled for Phase 7)
- **Decided By:** Spec Mandate (Section 5)
- **Context:** Section 5 forbids hardcoded default passwords in Git, requires refusing production seed if `ADMIN_PASSWORD` is unset, and requires separating essentials from demo data.
- **Decision:** Build `python -m app.cli.seed` with explicit `--essentials` and `--demo` flags reading `ADMIN_EMAIL` and `ADMIN_PASSWORD` solely from environment variables and validating password strength.
- **Rationale:** Prevents accidental demo accounts or weak default credentials in production while keeping repeated local seeding idempotent.
- **Trade-offs / Risks:** Requires `.env` (or env vars) to define `ADMIN_PASSWORD` before running `--essentials`.
- **Files Affected:** [backend/app/cli/seed.py](file:///d:/CodegradeAi/backend/app/cli/seed.py), [backend/tests/test_seed.py](file:///d:/CodegradeAi/backend/tests/test_seed.py).

---

### ADR-010: Next.js 15 Standalone Docker Build & `<Suspense>` Search Param Boundaries
- **Status:** `ACCEPTED`
- **Date:** 2026-12-17
- **Phase:** Phase 1
- **Decided By:** AI Frontend Design + Build Verification
- **Context:** Next.js 15 Docker images must be minimal non-root images (Section 5) and pass static build checks (`npm run build`).
- **Decision:** Enable `output: "standalone"` in [next.config.ts](file:///d:/CodegradeAi/frontend/next.config.ts), include `public/.gitkeep` so the multi-stage Docker `COPY` never fails on an empty `public/` directory, and wrap all `useSearchParams()` components (`/verify-email`, `/reset-password`, `/accept-invite`) in `<Suspense>`.
- **Rationale:** Shrinks production frontend container size dramatically while avoiding Next.js 15 prerender build failures on query-token routes.
- **Trade-offs / Risks:** None.
- **Files Affected:** [frontend/next.config.ts](file:///d:/CodegradeAi/frontend/next.config.ts), [frontend/Dockerfile](file:///d:/CodegradeAi/frontend/Dockerfile), [frontend/public/.gitkeep](file:///d:/CodegradeAi/frontend/public/.gitkeep).

---

### ADR-011: Mandatory Living Documentation Synchronization Policy
- **Status:** `ACCEPTED`
- **Date:** 2026-12-18
- **Phase:** Phase 1
- **Decided By:** User Mandate + Team Workflow
- **Context:** Without explicit synchronization rules, implementation code, extracted features, AI decisions, test cases, and the AI Usage Log drift out of sync across phases.
- **Decision:** Enforce synchronized updates across [docs/FEATURES.md](file:///d:/CodegradeAi/docs/FEATURES.md), [docs/DECISIONS.md](file:///d:/CodegradeAi/docs/DECISIONS.md), [docs/AI_USAGE_LOG.md](file:///d:/CodegradeAi/docs/AI_USAGE_LOG.md), [docs/TEST_CASE_DOCUMENT.md](file:///d:/CodegradeAi/docs/TEST_CASE_DOCUMENT.md), and affected specs on every PR/change via [CONTRIBUTING.md](file:///d:/CodegradeAi/CONTRIBUTING.md) and [.github/PULL_REQUEST_TEMPLATE.md](file:///d:/CodegradeAi/.github/PULL_REQUEST_TEMPLATE.md).
- **Rationale:** Keeps project requirements, course deliverables (Sections 6–8), and actual code aligned continuously rather than reconstructing logs at the end of the semester.
- **Trade-offs / Risks:** Minor overhead per PR, paid back by zero end-of-project documentation scramble.
- **Files Affected:** [CONTRIBUTING.md](file:///d:/CodegradeAi/CONTRIBUTING.md), [.github/PULL_REQUEST_TEMPLATE.md](file:///d:/CodegradeAi/.github/PULL_REQUEST_TEMPLATE.md), [docs/FEATURES.md](file:///d:/CodegradeAi/docs/FEATURES.md), [docs/DECISIONS.md](file:///d:/CodegradeAi/docs/DECISIONS.md), [docs/AI_USAGE_LOG.md](file:///d:/CodegradeAi/docs/AI_USAGE_LOG.md).

---

### ADR-012: Per-Service `.dockerignore` for Clean Linux Build Contexts
- **Status:** `ACCEPTED`
- **Date:** 2026-12-18
- **Phase:** Phase 0–1
- **Decided By:** Team + AI Verification
- **Context:** Building Docker images from a Windows workspace that also holds local `.venv/`, `node_modules/`, `.next/`, and `.env` would upload huge host binaries into the Docker build context and risk copying `.env` into image layers.
- **Decision:** Add explicit `.dockerignore` files in `backend/`, `frontend/`, and `runner/` excluding `.venv/`, `node_modules/`, `.next/`, caches, SQLite DBs, and `.env*`.
- **Rationale:** Reduces build context transfers from hundreds of MBs to a few KBs and guarantees local secrets in `.env` are never baked into container images.
- **Trade-offs / Risks:** None.
- **Files Affected:** [backend/.dockerignore](file:///d:/CodegradeAi/backend/.dockerignore), [frontend/.dockerignore](file:///d:/CodegradeAi/frontend/.dockerignore), [runner/.dockerignore](file:///d:/CodegradeAi/runner/.dockerignore).

---

### ADR-013: Single-Source-of-Truth `POSTGRES_*` Assembly & Direct Alembic Engine
- **Status:** `ACCEPTED`
- **Date:** 2026-12-18
- **Phase:** Phase 1
- **Decided By:** AI Debugging + Team Verification
- **Context:** Having both `POSTGRES_PASSWORD` and a separate `DATABASE_URL` containing the password in `.env` caused authentication failure (`FATAL: password authentication failed`) when `POSTGRES_PASSWORD` was updated without updating `DATABASE_URL`. Additionally, URL-encoding special characters (`%`) in passwords breaks `configparser` inside `alembic/env.py` if passed through `config.set_main_option`.
- **Decision:** Pass `POSTGRES_HOST`, `POSTGRES_PORT`, `POSTGRES_DB`, `POSTGRES_USER`, and `POSTGRES_PASSWORD` into `backend` and `worker` in `docker-compose.yml`, assemble `database_url` via `urllib.parse.quote_plus` inside `Settings` when `DATABASE_URL` is unset, and instantiate `create_engine(settings.database_url)` directly in `backend/alembic/env.py`.
- **Rationale:** Eliminates duplicate-password drift in `.env`, safely supports special characters in PostgreSQL passwords, and keeps explicit `DATABASE_URL` overrides working for SQLite tests or external databases.
- **Trade-offs / Risks:** None.
- **Files Affected:** [backend/app/core/config.py](file:///d:/CodegradeAi/backend/app/core/config.py), [backend/alembic/env.py](file:///d:/CodegradeAi/backend/alembic/env.py), [docker-compose.yml](file:///d:/CodegradeAi/docker-compose.yml), [.env.example](file:///d:/CodegradeAi/.env.example).

---

### ADR-014: Runtime Next.js Route Handlers for `/api/*` and `/health` Proxying
- **Status:** `ACCEPTED`
- **Date:** 2026-12-18
- **Phase:** Phase 1 (supersedes build-time `rewrites()` aspect of ADR-005)
- **Decided By:** AI Debugging + Live Docker Verification
- **Context:** Next.js `rewrites()` in `next.config.ts` is evaluated at Docker **build time** (`npm run build`), baking `http://localhost:8000` into `.next/routes-manifest.json` and causing `ECONNREFUSED` inside the Docker `frontend` container where FastAPI lives at `http://backend:8000`.
- **Decision:** Replace `rewrites()` in `next.config.ts` with dynamic App Router Route Handlers (`frontend/src/app/health/route.ts` and `frontend/src/app/api/[...path]/route.ts`) reading `process.env.INTERNAL_API_URL` at request time and forwarding cookies, CSRF headers, raw bodies, and `Set-Cookie` headers.
- **Rationale:** Keeps the built Docker image environment-agnostic (`INTERNAL_API_URL` works identically for `http://backend:8000` in Compose and `http://localhost:8000` in local dev) while preserving same-origin session cookies.
- **Trade-offs / Risks:** Minimal Node.js proxy hop per API request; trivial to place Nginx/Traefik in front later if needed.
- **Files Affected:** [frontend/next.config.ts](file:///d:/CodegradeAi/frontend/next.config.ts), [frontend/src/app/health/route.ts](file:///d:/CodegradeAi/frontend/src/app/health/route.ts), [frontend/src/app/api/[...path]/route.ts](file:///d:/CodegradeAi/frontend/src/app/api/[...path]/route.ts).

---

### ADR-015: Per-Test-Case Ephemeral Containers over Single Container per Submission
- **Status:** `ACCEPTED`
- **Date:** 2026-12-24
- **Phase:** Phase 2
- **Decided By:** Senior Engineering Security Review
- **Context:** Student submissions run across multiple public and hidden test cases. We need maximum isolation between cases while maintaining `<10s` median verdict latency at `N=50`.
- **Options Considered:**
  1. Single container per submission looping over test cases via a persistent bootstrap process.
  2. Fresh disposable container per test case (compile + exec isolated inside that container, killed and removed in `finally`).
- **Decision:** Choose **Option 2 (per-test-case ephemeral containers)** with a per-run random nonce marker separating compile output from runtime stdout.
- **Rationale:** In Option 1, the bootstrap loop and student code share UID `10001` and the same PID namespace—a malicious student program could `SIGKILL` the bootstrap, hijack its stdout FD, or leave background processes/tmp files that poison subsequent cases. Option 2 eliminates all cross-case tampering and cleanly isolates cgroup OOM kills (`MLE`) and fork bombs (`--pids-limit`).
- **Trade-offs / Risks:** Slightly higher container creation overhead (~100–250ms per case on Linux; compiled languages recompile per case, mitigated by `-O2` and `stop_on_first_fail=True` short-circuiting). Revisit with compile-once artifact caching only if Phase 8 `N=50` simulation exceeds the 10s median target.
- **Files Affected:** [runner/app/sandbox.py](file:///d:/CodegradeAi/runner/app/sandbox.py), [runner/sandboxes/run.sh](file:///d:/CodegradeAi/runner/sandboxes/run.sh).

---

### ADR-016: `stdin` Length-Prefixed Framing with Unlinked FD & Compile FD Close
- **Status:** `ACCEPTED`
- **Date:** 2026-12-24
- **Phase:** Phase 2
- **Decided By:** Senior Engineering Security Review
- **Context:** `docker-socket-proxy` blocks `VOLUMES=0`, and containers run with `--read-only` rootfs plus `--tmpfs /workspace:rw,nosuid,nodev,size=32m`. Passing source code via `put_archive` into `/workspace` fails or gets shadowed by the runtime `tmpfs` mount. Passing source via env vars hits Linux `ARG_MAX` (128 KB).
- **Options Considered:**
  1. Bind-mount host temp directories (rejected: requires `VOLUMES=1` on socket proxy, widening host compromise surface).
  2. Pass source code via environment variable (rejected: `ARG_MAX` limit and shell quoting pitfalls).
  3. Frame `<src_byte_len>\n<src_bytes><stdin_bytes>` over container `stdin` into `/opt/sandbox/run.sh`, read exact byte count with GNU `dd iflag=fullblock`, buffer test input to `/workspace/.cg_in`, bind to fd `3`, immediately unlink `.cg_in`, and **close fd `3` (`3<&-`) during compilation** before `exec`-ing student code.
- **Decision:** Adopt **Option 3**.
- **Rationale:** Works with `VOLUMES=0` and `--read-only` rootfs, handles UTF-8 and arbitrary source sizes cleanly, removes `.cg_in` from the filesystem before student code runs, and closes fd `3` during `gcc`/`g++`/`javac` so attacks like `#include "/proc/self/fd/3"` cannot exfiltrate hidden test inputs at compile time.
- **Trade-offs / Risks:** Requires `run.sh` to stay in LF line endings (enforced via `.gitattributes`).
- **Files Affected:** [runner/sandboxes/run.sh](file:///d:/CodegradeAi/runner/sandboxes/run.sh), [runner/app/sandbox.py](file:///d:/CodegradeAi/runner/app/sandbox.py), [.gitattributes](file:///d:/CodegradeAi/.gitattributes).

---

### ADR-017: Internal Runner Authentication Token with Production Fail-Closed
- **Status:** `ACCEPTED`
- **Date:** 2026-12-24
- **Phase:** Phase 2
- **Decided By:** Senior Engineering Security Review
- **Context:** `runner` sits on `backend_net` so `worker` (and later `backend`) can call `/execute`. Network isolation alone should be backed by defense-in-depth service authentication.
- **Options Considered:**
  1. Trust Docker network topology alone (no auth header).
  2. Require shared `RUNNER_INTERNAL_TOKEN` checked via `secrets.compare_digest` on `X-Runner-Token`, failing closed (`503`) in production if unset.
- **Decision:** Adopt **Option 2**.
- **Rationale:** Prevents unauthenticated lateral execution if another container on `backend_net` is compromised or misconfigured, while allowing frictionless local unit testing when `APP_ENV=development` and token is empty.
- **Trade-offs / Risks:** Operators must set `RUNNER_INTERNAL_TOKEN` in `.env` before deploying with `APP_ENV=production`.
- **Files Affected:** [runner/app/main.py](file:///d:/CodegradeAi/runner/app/main.py), [backend/app/services/runner_client.py](file:///d:/CodegradeAi/backend/app/services/runner_client.py), [.env.example](file:///d:/CodegradeAi/.env.example), [docker-compose.yml](file:///d:/CodegradeAi/docker-compose.yml).

---

### ADR-018: Atomic SQL Claim for Submission Judging & Stuck-Job Reaper
- **Status:** `ACCEPTED`
- **Date:** 2026-12-24
- **Phase:** Phase 2
- **Decided By:** Senior Engineering Architecture Review
- **Context:** Multiple concurrent workers can pop Redis or sweep PostgreSQL simultaneously. A naive `SELECT` then `UPDATE` risks double-judging submissions, and a worker crash mid-execution leaves rows stuck in `RUNNING`.
- **Options Considered:**
  1. Naive ORM `SELECT` check before setting `RUNNING` (rejected: classic TOCTOU race condition).
  2. Redis-only locks (rejected: lost if Redis restarts; no single source of truth).
  3. Conditional SQL `UPDATE submissions SET status='RUNNING', started_at=:now WHERE id=:id AND status='QUEUED'` checking `rowcount == 1`, paired with exponential `IE` retries (`next_retry_at`) and a periodic `reap_stuck_jobs` reaper.
- **Decision:** Adopt **Option 3**.
- **Rationale:** PostgreSQL guarantees atomic row-level claim without extra coordination infrastructure, survives Redis restarts, never blames students for transient `IE` infrastructure errors, and surfaces exhausted `IE` jobs in the Admin `judging_queue.failed` monitor.
- **Trade-offs / Risks:** `reap_stuck_jobs` assumes `judge_stuck_timeout_seconds` exceeds the worst-case batch runtime; configured via env var (`120s` default).
- **Files Affected:** [backend/app/services/judge_worker.py](file:///d:/CodegradeAi/backend/app/services/judge_worker.py), [backend/app/worker/main.py](file:///d:/CodegradeAi/backend/app/worker/main.py), [backend/app/models/submission.py](file:///d:/CodegradeAi/backend/app/models/submission.py).

---

### ADR-019: Strict `isfinite` Guard in Float-Tolerance Comparator
- **Status:** `ACCEPTED`
- **Date:** 2026-12-24
- **Phase:** Phase 2
- **Decided By:** Security & Edge-Case Review
- **Context:** Standard Python `abs(float("nan") - float("nan")) <= tol` evaluates to `False`, but naive string equality `a_tok == e_tok` or `inf == inf` can falsely accept non-finite cheating outputs in `FLOAT_TOLERANCE` mode (`TC-UNIT-04`).
- **Options Considered:**
  1. Pure `abs(a - e) <= tol`.
  2. Token comparison checking `math.isfinite()` on both parsed values (including identical-string tokens) with combined absolute/relative tolerance `tol * max(1.0, abs(e))`.
- **Decision:** Adopt **Option 2**.
- **Rationale:** Rejects `nan`, `NaN`, `inf`, `-inf`, and negative/non-finite tolerances unconditionally while staying numerically sound for both small and large floating-point answers.
- **Trade-offs / Risks:** None.
- **Files Affected:** [backend/app/services/comparators.py](file:///d:/CodegradeAi/backend/app/services/comparators.py), [backend/tests/test_comparators.py](file:///d:/CodegradeAi/backend/tests/test_comparators.py).

---

### ADR-020: Reference Verification Invalidation, ZIP Security & Zero-HTML Markdown
- **Status:** `ACCEPTED`
- **Date:** 2026-12-24
- **Phase:** Phase 3
- **Decided By:** Team + AI Assistant
- **Context:** Phase 3 introduces Teacher-uploaded ZIP/JSON/CSV test suites, Markdown problem statements, and a mandatory pre-publish reference verification gate.
- **Options Considered:**
  1. Render Markdown via raw HTML (`dangerouslySetInnerHTML`) and trust ZIP filenames/sizes; keep `reference_verified_at` sticky after edits.
  2. Render Markdown purely via React text nodes (`MarkdownPreview`), harden ZIP parsing against Zip Slip (`..`), symlinks, and decompression bombs (`>10 MB`), and automatically clear `reference_verified_at` whenever any test case, execution limit, comparator, or reference solution is modified.
- **Decision:** Adopt **Option 2**.
- **Rationale:** Eliminates Stored XSS in problem statements with zero extra npm dependencies, stops malicious archives before extraction, and prevents stale verification stamps from allowing broken/untested cases to be published.
- **Trade-offs / Risks:** Custom Markdown preview supports the core subset (headings, bold/italic, inline code, fenced code blocks, lists, paragraphs); rich tables/math can be added safely as AST nodes later if needed.
- **Files Affected:** [backend/app/services/testcase_import.py](file:///d:/CodegradeAi/backend/app/services/testcase_import.py), [backend/app/services/problem_service.py](file:///d:/CodegradeAi/backend/app/services/problem_service.py), [frontend/src/components/MarkdownPreview.tsx](file:///d:/CodegradeAi/frontend/src/components/MarkdownPreview.tsx).

---

### ADR-021: Shared Repository AI Agent Rules via `AGENTS.md`
- **Status:** `ACCEPTED`
- **Date:** 2026-12-24
- **Phase:** Phase 3
- **Decided By:** Team + AI Assistant
- **Step / Action Taken:** Created a single version-controlled [AGENTS.md](file:///d:/CodegradeAi/AGENTS.md) at the repository root and upgraded the ADR template in `docs/DECISIONS.md` so every AI agent used by either group partner automatically enforces side-by-side doc updates and records both why each step was taken and why other alternatives/actions were NOT taken.
- **Reason Behind the Decision (Why Taken):** Both team members collaborate on Git branches using AI coding agents; putting always-on rules in `AGENTS.md` guarantees automatic discovery by Antigravity as well as other common coding agents (Codex, Cursor, Copilot, Claude Code) after `git pull`, preventing documentation drift and ensuring every decision captures rejected alternatives.
- **Alternatives & Actions Not Taken (and Why Rejected):**
  1. *Machine-local global config (`~/.gemini/config/`):* **Not taken** because global machine configs are not committed to Git and would never sync to the group partner's machine.
  2. *Duplicating identical rules across both `AGENTS.md` and `.agents/rules/*.md`:* **Not taken** because duplicating rule text wastes agent context budget and risks the two copies drifting out of sync; `AGENTS.md` is already auto-discovered as an always-on workspace rule.
  3. *Relying only on `CONTRIBUTING.md` prose:* **Not taken** because AI coding agents do not auto-load `CONTRIBUTING.md` on every conversation turn unless explicitly opened.
- **Trade-offs / Risks:** Team members must keep `AGENTS.md` concise (well under the 24 KB rule limit) so it stays inlined cleanly in every session.
- **Files Affected:** [AGENTS.md](file:///d:/CodegradeAi/AGENTS.md), [docs/DECISIONS.md](file:///d:/CodegradeAi/docs/DECISIONS.md), [CONTRIBUTING.md](file:///d:/CodegradeAi/CONTRIBUTING.md), [.github/PULL_REQUEST_TEMPLATE.md](file:///d:/CodegradeAi/.github/PULL_REQUEST_TEMPLATE.md).

---

### ADR-022: Modular Decomposition, Post-Marker `TLE` Timing & SQL Pagination Fixes
- **Status:** `ACCEPTED`
- **Date:** 2026-12-25
- **Phase:** Phase 2–3 Hardening
- **Decided By:** Team + AI Assistant (Code Quality Audit)
- **Context:** A codebase quality audit found (1) oversized monolithic files (`edit/page.tsx` at 1,001 lines, `problems.py` 776, `admin.py` 690, `auth.py` 568, `sandbox.py` 457, `users/page.tsx` 436), (2) a false-`TLE` bug in `runner/app/sandbox.py` where `elapsed_ms` included `g++`/`javac` compile time, (3) `list_problems` loading full test-case blobs via `selectinload(Problem.test_cases)` into RAM, (4) `PUBLISHED` problems staying `PUBLISHED` when edits cleared `reference_verified_at`, (5) unbounded `await file.read()` before upload size checks, and (6) missing `runner/ruff.toml` plus minor deprecation warnings (`HTTP_422_UNPROCESSABLE_ENTITY`, `TestCaseInput` pytest warning).
- **Step / Action Taken:**
  1. Split `runner/app/sandbox.py` into `container_spec.py`, `stream_io.py` (with `StreamReadResult` tracking `marker_seen` and post-marker `run_elapsed_ms` separately from `compile_deadline`), and `sandbox.py`; added `runner/ruff.toml` and `__test__ = False` on `TestCaseInput`.
  2. Split `backend/app/api/problems.py`, `admin.py`, and `auth.py` into cohesive Python packages (`helpers`, `bank`, `cases`, `verification`; `users`, `csv_import`, `system`; `helpers`, `session_routes`, `recovery_routes`), keeping all URL paths and `monkeypatch` targets backwards-compatible.
  3. Replaced `selectinload(Problem.test_cases)` in `list_problems` with SQL `COUNT`/`OFFSET`/`LIMIT` + `GROUP BY` `fetch_case_counts_by_problem()`, bounded `await file.read(MAX + 1)` on bulk/CSV uploads, reverted `PUBLISHED` -> `DRAFT` inside `invalidate_reference_verification()`, replaced `HTTP_422_UNPROCESSABLE_ENTITY` with `HTTP_422_UNPROCESSABLE_CONTENT`, and updated the Compose `ADMIN_PASSWORD` fallback to include digits.
  4. Split `frontend/src/app/teacher/problems/[id]/edit/page.tsx` into 4 tab components (`StatementTab`, `StarterCodeTab`, `TestCasesTab`, `ReferenceSolutionTab`) and `frontend/src/app/admin/(protected)/users/page.tsx` into `CreateUserModal` and `CsvImportModal`.
- **Reason Behind the Decision (Why Taken):** Eliminates false `TLE` verdicts on valid compiled C++/Java submissions, prevents memory exhaustion on question-bank listing and file uploads, prevents stale unverified problems from staying published, enforces uniform `ruff` cleanliness across both `backend` and `runner`, raises backend coverage to `88%`, and keeps every source file small enough to read and review quickly.
- **Alternatives & Actions Not Taken (and Why Rejected):**
  1. *Leaving monolithic files intact until Phase 10:* **Not taken** because Phase 4–6 will add significant test-taking, AI judging, and review UI logic on top of these modules, compounding review difficulty and merge conflicts between teammates.
  2. *Keeping `elapsed_ms` from container start with a larger fixed buffer (e.g., `+2s`):* **Not taken** because compile duration varies by load and code size, so a fixed buffer either lets slow infinite loops slip past `time_limit_ms` or still triggers false `TLE` under concurrent 50-user load.
  3. *Splitting `Problem` API routes into separate URL prefixes:* **Not taken** because changing existing endpoint paths would break frontend callers and API contracts; Python sub-routers preserve every exact URL.
- **Trade-offs / Risks:** Slightly more files to navigate, offset by clear domain boundaries (`<= ~320` lines per file). Note that `execute_batch` still compiles once per test case inside ephemeral containers—addressed separately if 50-user load testing shows compile latency bottlenecks.
- **Files Affected:** [runner/ruff.toml](file:///d:/CodegradeAi/runner/ruff.toml), [runner/app/container_spec.py](file:///d:/CodegradeAi/runner/app/container_spec.py), [runner/app/stream_io.py](file:///d:/CodegradeAi/runner/app/stream_io.py), [runner/app/sandbox.py](file:///d:/CodegradeAi/runner/app/sandbox.py), [runner/app/schemas.py](file:///d:/CodegradeAi/runner/app/schemas.py), [backend/app/api/problems/](file:///d:/CodegradeAi/backend/app/api/problems/__init__.py), [backend/app/api/admin/](file:///d:/CodegradeAi/backend/app/api/admin/__init__.py), [backend/app/api/auth/](file:///d:/CodegradeAi/backend/app/api/auth/__init__.py), [backend/app/services/problem_service.py](file:///d:/CodegradeAi/backend/app/services/problem_service.py), [docker-compose.yml](file:///d:/CodegradeAi/docker-compose.yml), [frontend/src/components/teacher/problem-editor/](file:///d:/CodegradeAi/frontend/src/components/teacher/problem-editor/StatementTab.tsx), [frontend/src/components/admin/](file:///d:/CodegradeAi/frontend/src/components/admin/CreateUserModal.tsx), [backend/tests/test_problems.py](file:///d:/CodegradeAi/backend/tests/test_problems.py), [runner/tests/test_sandbox_unit.py](file:///d:/CodegradeAi/runner/tests/test_sandbox_unit.py).

---

### ADR-023: Output DTO Email Serialization Resilience (`UserOut.email: str`)
- **Status:** `ACCEPTED`
- **Date:** 2026-12-25
- **Phase:** Phase 1–3 Live Stack Fix
- **Decided By:** Team + AI Assistant (500 Error Diagnosis)
- **Context:** Live Docker Compose testing returned HTTP 500 on three endpoints: `GET /api/admin/system/status` (`UndefinedTable: relation "submissions" does not exist`), `GET /api/problems` (`UndefinedTable: relation "problems" does not exist`), and `GET /api/admin/users` (`ValidationError` inside `UserOut.model_validate` rejecting a legacy `admin@codegrade.local` row created before `@codegrade.local` was replaced with `@codegrade.dev`).
- **Step / Action Taken:**
  1. Changed `UserOut.email` from `EmailStr` to `str` in `backend/app/schemas/auth.py` while keeping `EmailStr` validation on all write/input schemas (`RegisterRequest`, `LoginRequest`, `ResendVerificationRequest`, `ForgotPasswordRequest`, `AdminUserCreate`, `AdminUserUpdate`, `PlatformSettingsUpdate`).
  2. Added regression test `test_admin_list_users_serializes_legacy_reserved_tld_email` in `backend/tests/test_admin_users_csv.py`.
  3. Rebuilt `backend` and `worker` and ran `alembic upgrade head` in the running Docker PostgreSQL database (advancing from `0001_phase1_core` to `0003_phase3_problems`).
- **Reason Behind the Decision (Why Taken):** Output DTOs represent already-persisted database rows and must never crash an entire listing endpoint with HTTP 500 if a legacy or reserved-TLD email exists. Using `str` on `UserOut.email` matches `AuditLogOut`, `EmailLogOut`, and `PlatformSettingsOut`, while keeping strict `EmailStr` validation on incoming requests prevents new invalid/reserved-TLD emails from being accepted.
- **Alternatives & Actions Not Taken (and Why Rejected):**
  1. *Manually deleting `admin@codegrade.local` without changing `UserOut`:* **Not taken** because any future imported or migrated legacy row would break `GET /api/admin/users` again with an unhandled HTTP 500.
  2. *Removing `EmailStr` from input schemas:* **Not taken** because new account creation, login, and settings updates should still validate email format and reject reserved TLDs like `.local`.
- **Trade-offs / Risks:** `UserOut` no longer re-validates persisted emails on read; write-path validation remains enforced by `EmailStr` on all mutating endpoints and `seed_essentials()`.
- **Files Affected:** [backend/app/schemas/auth.py](file:///d:/CodegradeAi/backend/app/schemas/auth.py), [backend/tests/test_admin_users_csv.py](file:///d:/CodegradeAi/backend/tests/test_admin_users_csv.py), [docs/AI_USAGE_LOG.md](file:///d:/CodegradeAi/docs/AI_USAGE_LOG.md), [docs/TEST_CASE_DOCUMENT.md](file:///d:/CodegradeAi/docs/TEST_CASE_DOCUMENT.md).

---

### ADR-024: Compose Auto-Built Sandbox Images & Concurrent Judge Worker Pool
- **Status:** `ACCEPTED`
- **Date:** 2026-12-25
- **Phase:** Phase 2–3 Pre-Phase 4 Fixup
- **Decided By:** Team + AI Assistant (Gap Analysis Fixup)
- **Context:** Gap analysis identified two operational blockers before Phase 4: (1) `codegrade-lang-{python,cpp,java,javascript}:latest` images were not built automatically by `docker compose up`, breaking Section 1 single-command startup and Phase 3 reference verification; (2) `backend/app/worker/main.py` only consumed `EMAIL_QUEUE_KEY` and never popped `JUDGE_QUEUE_KEY` or ran judging concurrently via `WORKER_CONCURRENCY`.
- **Step / Action Taken:**
  1. Added 4 one-shot build services (`sandbox-python`, `sandbox-cpp`, `sandbox-java`, `sandbox-javascript`) in `docker-compose.yml` (`entrypoint: ["/bin/sh", "-c", "exit 0"]`, `restart: "no"`) wired into `runner.depends_on` with `condition: service_completed_successfully`.
  2. Added `.gitattributes` (`*.sh text eol=lf`) and CRLF -> LF stripping (`sed -i 's/\r$//' /opt/sandbox/run.sh`) in all 4 sandbox Dockerfiles to protect Windows clones from broken shebang execution.
  3. Added `load_cases_for_submission()` and `process_submission_from_db()` in `backend/app/services/judge_worker.py` (gracefully marking orphan submissions without test cases as `IE`).
  4. Wired `JUDGE_QUEUE_KEY` consumption with `ThreadPoolExecutor` + `threading.BoundedSemaphore(WORKER_CONCURRENCY)` backpressure into `backend/app/worker/main.py`, opening a dedicated SQLAlchemy `SessionLocal()` per thread and keeping email delivery responsive when judge slots are full, plus 3 new unit tests in `backend/tests/test_judge_worker.py`.
- **Reason Behind the Decision (Why Taken):** Ensures a single `docker compose up --build` prepares all 4 language runtime images with zero host scripts, prevents Windows CRLF `run.sh` errors, and makes background judging genuinely concurrent and thread-safe before Phase 4 submission routes are added.
- **Alternatives & Actions Not Taken (and Why Rejected):**
  1. *Requiring developers to run `runner/sandboxes/build.sh` manually on the host:* **Not taken** because Section 1 requires starting the entire system with `docker compose up` and nothing else installed on the host.
  2. *Sharing a single SQLAlchemy `Session` across worker threads:* **Not taken** because SQLAlchemy sessions are not thread-safe and concurrent commits would corrupt state.
  3. *Keeping a sequential single-threaded worker loop:* **Not taken** because 50-user concurrency requires parallel judging while keeping background email delivery responsive.
- **Trade-offs / Risks:** First-time pull of `gcc:13-bookworm` and `eclipse-temurin:21-jdk-jammy` requires substantial Docker disk space (live build was blocked locally when host `C:` hit `0.00 GB` free during `gcc:13-bookworm` pull; switching C++/Java sandboxes to lightweight Alpine images is recommended after Docker Desktop storage is recovered).
- **Files Affected:** [.gitattributes](file:///d:/CodegradeAi/.gitattributes), [docker-compose.yml](file:///d:/CodegradeAi/docker-compose.yml), [runner/sandboxes/python/Dockerfile](file:///d:/CodegradeAi/runner/sandboxes/python/Dockerfile), [runner/sandboxes/cpp/Dockerfile](file:///d:/CodegradeAi/runner/sandboxes/cpp/Dockerfile), [runner/sandboxes/java/Dockerfile](file:///d:/CodegradeAi/runner/sandboxes/java/Dockerfile), [runner/sandboxes/javascript/Dockerfile](file:///d:/CodegradeAi/runner/sandboxes/javascript/Dockerfile), [backend/app/services/judge_worker.py](file:///d:/CodegradeAi/backend/app/services/judge_worker.py), [backend/app/worker/main.py](file:///d:/CodegradeAi/backend/app/worker/main.py), [backend/tests/test_judge_worker.py](file:///d:/CodegradeAi/backend/tests/test_judge_worker.py).

---

### ADR-025: Singleton Redis Pool, Isolated Email Pool & Non-Blocking `scan_iter`
- **Status:** `ACCEPTED`
- **Date:** 2026-12-29
- **Phase:** Pre-Phase 4 Hardening
- **Decided By:** Senior Engineering Audit + Team Request
- **Context:** Whole-project workflow gap analysis identified three scalability issues before Phase 4's high-frequency autosave/Run/polling traffic: (1) `get_redis_client()` constructed a new `ConnectionPool` on every call/loop tick; (2) `worker/main.py` executed synchronous SMTP calls (up to `10s` timeout) directly on the judge dispatcher loop, risking stalled judging during SMTP slowdowns; (3) `GET /api/admin/system/status` called blocking `redis_client.keys("worker:heartbeat:*")`.
- **Step / Action Taken:**
  1. Cached a thread-safe singleton Redis client keyed by `settings.redis_url` with `health_check_interval=30` in `backend/app/db/session.py`.
  2. Added a dedicated 2-thread `email-worker` `ThreadPoolExecutor` + `BoundedSemaphore(2)` in `backend/app/worker/main.py` so both Redis email delivery and 10s DB email sweeps execute off the judge dispatcher thread.
  3. Replaced `redis_client.keys(...)` with `redis_client.scan_iter(match="worker:heartbeat:*", count=100)` in `backend/app/api/admin/system.py`.
- **Reason Behind the Decision (Why Taken):** Eliminates socket/pool churn under 50-user concurrency, isolates slow SMTP from judge latency (`<10s` median target), and prevents blocking Redis during admin monitor polling.
- **Alternatives & Actions Not Taken (and Why Rejected):**
  1. *Leaving per-call `Redis.from_url()` and relying on garbage collection:* **Not taken** because repeated pool creation risks socket exhaustion and latency spikes during Phase 4/8 load.
  2. *Setting a global `socket_timeout` on the shared Redis client:* **Not taken** because `blpop(timeout=3)` legitimately blocks and a shorter socket timeout would trigger spurious disconnects.
  3. *Spawning a separate `email-worker` container in Compose:* **Not taken** because adding another container adds memory overhead with no benefit over a bounded 2-thread pool in the existing `worker` service.
- **Trade-offs / Risks:** `email_workers=2` is fixed at 2 threads (sufficient for transactional SMTP without adding unnecessary env knobs).
- **Files Affected:** [backend/app/db/session.py](file:///d:/CodegradeAi/backend/app/db/session.py), [backend/app/worker/main.py](file:///d:/CodegradeAi/backend/app/worker/main.py), [backend/app/api/admin/system.py](file:///d:/CodegradeAi/backend/app/api/admin/system.py), [backend/tests/test_pre_phase4_hardening.py](file:///d:/CodegradeAi/backend/tests/test_pre_phase4_hardening.py).

---

### ADR-026: Next.js Proxy Security Header Forwarding, `X-Forwarded-For` Trust Gate & Body Cap
- **Status:** `ACCEPTED`
- **Date:** 2026-12-29
- **Phase:** Pre-Phase 4 Hardening
- **Decided By:** Senior Engineering Security Audit + Team Request
- **Context:** Auditing the runtime Next.js proxy (`frontend/src/app/api/[...path]/route.ts`) and `frontend/next.config.ts` revealed four edge-security gaps: (1) `/api/*` responses dropped FastAPI's security headers (`CSP`, `X-Frame-Options`, `X-Content-Type-Options`, `Referrer-Policy`, `Permissions-Policy`, `X-Request-ID`); (2) client-supplied `X-Forwarded-For` was blindly forwarded, enabling IP spoofing against rate limiters; (3) `req.arrayBuffer()` buffered unbounded request bodies; (4) Next.js HTML routes emitted no security headers.
- **Step / Action Taken:**
  1. Forwarded FastAPI security response headers and `X-Request-ID` through `frontend/src/app/api/[...path]/route.ts`.
  2. Gated forwarding of `X-Forwarded-For` behind `TRUST_PROXY_HEADERS === "true"` (default `false` in `.env.example` and `docker-compose.yml`).
  3. Added `hasUnsafeSegment()` path traversal check (`400`) and streaming `readBoundedBody()` capped at `12 MB` (`413`) in the proxy.
  4. Added `headers()` in `frontend/next.config.ts` setting `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy`, `Permissions-Policy`, and `Content-Security-Policy: frame-ancestors 'none'; base-uri 'self'; object-src 'none'`.
- **Reason Behind the Decision (Why Taken):** Preserves end-to-end defense-in-depth headers on both API and HTML responses, blocks `X-Forwarded-For` spoofing by default, prevents proxy memory exhaustion from oversized uploads, and rejects traversal segments early.
- **Alternatives & Actions Not Taken (and Why Rejected):**
  1. *Applying `default-src 'self'` CSP on Next.js HTML responses:* **Not taken** because Next.js 15 inline hydration scripts and Phase 4 Monaco Editor web workers require either nonces or worker/blob allowances; strict `default-src 'self'` stays on FastAPI JSON responses while HTML pages enforce clickjacking/object/base-URI protection now.
  2. *Unconditionally stripping `X-Forwarded-For` even behind a real proxy:* **Not taken** because production deployments behind Nginx/Cloudflare need per-client IPs for shared-network rate limiting once a trusted proxy overwrites the header.
- **Trade-offs / Risks:** In default direct-Compose dev (`TRUST_PROXY_HEADERS=false`), all proxied requests share the `frontend` container IP for IP-based rate limits; per-account lockout (`MAX_LOGIN_ATTEMPTS`) still isolates individual accounts.
- **Files Affected:** [frontend/src/app/api/[...path]/route.ts](file:///d:/CodegradeAi/frontend/src/app/api/[...path]/route.ts), [frontend/next.config.ts](file:///d:/CodegradeAi/frontend/next.config.ts), [.env.example](file:///d:/CodegradeAi/.env.example), [docker-compose.yml](file:///d:/CodegradeAi/docker-compose.yml).

---

### ADR-027: Server-Authoritative Exam Window, Enrollment Gate & In-Flight Submission Lock
- **Status:** `ACCEPTED`
- **Date:** 2026-12-29
- **Phase:** Phase 4
- **Decided By:** Senior Engineering Security Design
- **Context:** Timed exams require enforcing exam start/end deadlines without trusting client clocks, preventing students from peeking at unreleased exam questions by guessing problem UUIDs, blocking parallel double-submissions, and auto-submitting saved drafts at expiry.
- **Step / Action Taken:**
  1. Stored `started_at` and `expires_at = min(started_at + duration_minutes, test.closes_at)` on `test_enrollments` using server UTC (`compute_effective_deadline`), returning `server_time` with test payloads so the UI timer only corrects display drift.
  2. Gated `GET /api/student/problems/{problem_id}` via `ensure_student_can_access_problem()` (`403` unless enrolled in a test containing that problem with `opens_at <= now`).
  3. Enforced `has_in_flight_submission()` returning `409 Conflict` when a `QUEUED` or `RUNNING` submission already exists for `(student, test, problem)`.
  4. Added `auto_submit_expired_enrollments()` into `worker/main.py` (every 30s) submitting the latest non-empty `CodeDraft` per problem when `expires_at <= now`.
  5. Added batch foreign-key constraints on `submissions` (`test_id`, `problem_id`) and `submission_case_results` (`test_case_id`) in `0004_phase4_tests_and_ide.py`.
- **Reason Behind the Decision (Why Taken):** Prevents client-clock tampering, closes the Phase 3 unreleased-problem peek vulnerability, enforces fair submission limits, and ensures students never lose saved drafts at timer expiration.
- **Alternatives & Actions Not Taken (and Why Rejected):**
  1. *Leaving `GET /api/student/problems/{id}` open to any `PUBLISHED` problem:* **Not taken** because students could inspect exam problems early before `opens_at` or without enrolling.
  2. *Triggering auto-submit only from a browser `setTimeout` when the timer hits `00:00`:* **Not taken** because closing the tab or losing Wi-Fi would prevent submission.
  3. *Allowing students to keep `PUT /draft` open after `expires_at`:* **Not taken** because server-side `is_enrollment_active()` must reject post-deadline writes.
- **Trade-offs / Risks:** `auto_submit_expired_enrollments` runs on a 30s worker sweep (up to ~30s delay before queued auto-submission executes); `multi-teacher` problem editing remains intentionally collaborative/shared across teachers for bank reuse.
- **Files Affected:** [backend/app/models/test.py](file:///d:/CodegradeAi/backend/app/models/test.py), [backend/alembic/versions/0004_phase4_tests_and_ide.py](file:///d:/CodegradeAi/backend/alembic/versions/0004_phase4_tests_and_ide.py), [backend/app/services/test_service.py](file:///d:/CodegradeAi/backend/app/services/test_service.py), [backend/app/api/tests/student_routes.py](file:///d:/CodegradeAi/backend/app/api/tests/student_routes.py), [backend/app/api/problems/bank.py](file:///d:/CodegradeAi/backend/app/api/problems/bank.py), [backend/app/worker/main.py](file:///d:/CodegradeAi/backend/app/worker/main.py).

---

### ADR-028: Separate Non-Persisted Public `Run` vs Queued `Submit` & Dynamic Monaco Wrapper
- **Status:** `ACCEPTED`
- **Date:** 2026-12-29
- **Phase:** Phase 4
- **Decided By:** Senior Engineering Architecture
- **Context:** Students need fast feedback when testing code against public examples + custom `stdin` without consuming official submission limits or touching hidden test cases, plus a responsive split-pane code editor in Next.js 15 App Router.
- **Step / Action Taken:**
  1. Implemented `POST /api/student/tests/{test_id}/problems/{problem_id}/run` calling `get_public_test_cases()` only, running via `call_runner()` + `compare_outputs()`, rate-limited by `PlatformSettings.max_runs_per_minute`, without creating a `Submission` row.
  2. Implemented `POST .../submit` enqueuing into `JUDGE_QUEUE_KEY` + `SUBMISSION_RECEIVED` email, serialized via strict `StudentSubmissionOut`/`StudentCaseResultOut` where hidden rows return **only** `{ordinal, is_public: false, verdict}` (no `actual_output`, `input_text`, `expected_output_text`, `time_ms`, `memory_kb`, or `stderr`).
  3. Added `@monaco-editor/react` loaded via `next/dynamic` (`ssr: false`) inside `frontend/src/components/CodeEditor.tsx` with `onPasteCapture` reporting only character length to `/integrity-events`.
- **Reason Behind the Decision (Why Taken):** Keeps hidden cases completely unreachable during `Run`, preserves official submission quotas, protects Next.js SSR from Monaco `window` errors, and minimizes integrity telemetry (paste length only, not clipboard text).
- **Alternatives & Actions Not Taken (and Why Rejected):**
  1. *Sending hidden cases to `Run` and filtering output in the frontend:* **Not taken** because hidden inputs/outputs must never leave the server.
  2. *Recording raw pasted clipboard text in `integrity_events`:* **Not taken** for privacy/data minimization; timestamp and character length suffice for review.
  3. *Importing Monaco synchronously:* **Not taken** because Next.js 15 SSR fails on browser-only globals.
- **Trade-offs / Risks:** `npm install` + `next build` must run inside Docker/Node environment to install `@monaco-editor/react` and regenerate `package-lock.json`.
- **Files Affected:** [backend/app/api/tests/student_routes.py](file:///d:/CodegradeAi/backend/app/api/tests/student_routes.py), [backend/app/api/tests/helpers.py](file:///d:/CodegradeAi/backend/app/api/tests/helpers.py), [backend/app/schemas/test.py](file:///d:/CodegradeAi/backend/app/schemas/test.py), [frontend/package.json](file:///d:/CodegradeAi/frontend/package.json), [frontend/src/components/CodeEditor.tsx](file:///d:/CodegradeAi/frontend/src/components/CodeEditor.tsx), [frontend/src/app/student/tests/[id]/solve/page.tsx](file:///d:/CodegradeAi/frontend/src/app/student/tests/[id]/solve/page.tsx).

---

### ADR-029: Phase 4 Concurrency Hardening, `Run` Semaphore & Solve IDE Draft Safety
- **Status:** `ACCEPTED`
- **Date:** 2026-12-29
- **Phase:** Phase 4 Fixup
- **Decided By:** Senior Engineering Audit + Team Selection
- **Context:** Post-Phase-4 gap analysis flagged four concrete issues before moving to Phase 5: (1) TOCTOU race between `has_in_flight_submission()` and `enqueue_submission()` on concurrent `POST /submit` requests; (2) synchronous `POST /run` using up to `180s` timeout could saturate FastAPI's threadpool; (3) Solve IDE dropped unsaved edits when switching languages, did not flush pending debounced autosave on problem switch/unmount, lacked a Finish Test button & expiry lockout, and lacked a Submission History view; (4) Admin had no `/admin/tests` UI page despite `FEAT-208` being marked complete.
- **Step / Action Taken:**
  1. Added `for_update=True` (`with_for_update()`) on `TestEnrollment` strictly inside `submit_solution`, `start_test_attempt`, and `finish_test_attempt` (leaving `GET`, `draft`, and `run` lock-free).
  2. Added bounded `_RUN_SEMAPHORE = threading.BoundedSemaphore(8)` failing fast with `429` plus optional `max_timeout_s=30.0` parameter on `call_runner()` for `POST /run`.
  3. Updated `solve/page.tsx` with `localDraftsRef` map, `flushPendingDraft()` on problem/language switch/unmount/submit/finish/expiry, **Finish Test** button, expiry lockout/redirect, hidden-tab poll skip, `IE` user notice, and Submission History list.
  4. Added read-only `/admin/tests` overview UI page + sidebar nav link, and added `__test__ = False` on `TestCase`, `Test`, `TestProblem`, and `TestEnrollment` to silence pytest collection warnings.
- **Reason Behind the Decision (Why Taken):** Serializes concurrent submit/start/finish mutations on PostgreSQL without adding extra lock infrastructure, prevents `Run` spikes from starving API threads, protects student code from disappearing during language/problem switches, and makes Admin `FEAT-208` genuinely complete on both API and UI.
- **Alternatives & Actions Not Taken (and Why Rejected):**
  1. *Adding `with_for_update()` to `POST /run`:* **Not taken** because holding a database row lock across a synchronous HTTP call to the runner would stall concurrent autosaves and submissions.
  2. *Hand-editing `frontend/package-lock.json` for `@monaco-editor/react`:* **Not taken** because hand-edited lockfiles are fragile and insecure; `npm install` must regenerate `package-lock.json` inside Node/Docker before the next `npm ci` build.
- **Trade-offs / Risks:** `frontend/package-lock.json` still requires regeneration in a Node/Docker environment before `frontend/Dockerfile`'s `npm ci` will succeed; Monaco self-hosting (replacing default jsDelivr CDN) remains a follow-up for offline demos.
- **Files Affected:** [backend/app/api/tests/student_routes.py](file:///d:/CodegradeAi/backend/app/api/tests/student_routes.py), [backend/app/services/runner_client.py](file:///d:/CodegradeAi/backend/app/services/runner_client.py), [backend/app/models/problem.py](file:///d:/CodegradeAi/backend/app/models/problem.py), [backend/app/models/test.py](file:///d:/CodegradeAi/backend/app/models/test.py), [backend/tests/test_phase4_tests_ide.py](file:///d:/CodegradeAi/backend/tests/test_phase4_tests_ide.py), [frontend/src/app/student/tests/[id]/solve/page.tsx](file:///d:/CodegradeAi/frontend/src/app/student/tests/[id]/solve/page.tsx), [frontend/src/app/admin/(protected)/tests/page.tsx](file:///d:/CodegradeAi/frontend/src/app/admin/(protected)/tests/page.tsx), [frontend/src/app/admin/(protected)/layout.tsx](file:///d:/CodegradeAi/frontend/src/app/admin/(protected)/layout.tsx).

---

### ADR-030: Live Sandbox `tmpfs`, HAProxy Stream Framing & Post-Commit Redis Outbox
- **Status:** `ACCEPTED`
- **Date:** 2026-12-30
- **Phase:** Phase 2 & Phase 4 (Live Docker Bring-up)
- **Decided By:** Senior Engineering Live Verification
- **Context:** First full live Docker Compose run against `docker-socket-proxy` (HAProxy) and ephemeral sandbox containers exposed four real runtime defects invisible to mocked unit tests: (1) `/workspace` `tmpfs` lacked `uid=10001,gid=10001,mode=0700`, causing `Permission denied` creating `/workspace/main.py`; (2) calling `raw_sock.shutdown(1)` caused HAProxy inside `docker-socket-proxy` to drop upgraded attach stream responses while `run.sh` waited forever on `cat > /workspace/.cg_in`; (3) Docker defaults `tmpfs` to `noexec`, breaking execution of compiled C/C++ `/workspace/a.out`; (4) `enqueue_email` / `enqueue_submission` called `redis_client.lpush(...)` immediately after `db.flush()` before `db.commit()`, causing the worker to log `EmailLog <uuid> not found` when it popped jobs faster than PostgreSQL committed.
- **Step / Action Taken:**
  1. Updated `TMPFS_SPEC` in `runner/app/container_spec.py` to `{"/workspace": "rw,exec,nosuid,nodev,size=32m,uid=10001,gid=10001,mode=0700"}`.
  2. Updated stdin framing in `runner/app/container_spec.py` and `runner/sandboxes/run.sh` to length-prefix **both** source code and `stdin` (`<src_len>\n<src><in_len>\n<in>`) using an exact-byte reader (`read_exact_bytes`), keeping `3<&-` closed during compilation, and removed `raw_sock.shutdown(1)` in `runner/app/sandbox.py`.
  3. Removed empty `JAVA_TOOL_OPTIONS=""` from `runner/sandboxes/java/Dockerfile` to eliminate spurious `Picked up JAVA_TOOL_OPTIONS:` stderr output.
  4. Added `schedule_redis_lpush(db, redis_client, queue_key, job_id)` in `backend/app/db/session.py` using SQLAlchemy `after_commit` and `after_rollback` session listeners, and routed `enqueue_email` and `enqueue_submission` through it.
  5. Synced `frontend/package-lock.json` inside `node:22-alpine` (`npm install --package-lock-only --no-audit --no-fund`) so `frontend/Dockerfile`'s `npm ci` builds `@monaco-editor/react`.
- **Reason Behind the Decision (Why Taken):** Fixes all live sandbox permission/execution bugs while preserving `--read-only` rootfs, `--cap-drop=ALL`, `--network=none`, `--pids-limit=32`, and compile-time FD isolation; eliminates the Redis/PostgreSQL pre-commit race cleanly with zero extra infrastructure.
- **Alternatives & Actions Not Taken (and Why Rejected):**
  1. *Adding a `sleep()` before worker DB lookup or ignoring `not found` logs:* **Not taken** because it masks real race conditions, adds latency to every job, and still risks dropping jobs pushed by transactions that later roll back.
  2. *Mounting `/var/run/docker.sock` directly on `runner` to bypass HAProxy:* **Not taken** because removing `docker-socket-proxy` weakens the `ADR-002` least-privilege boundary (`VOLUMES=0`, `PRIVILEGED=0`, `NETWORKS=0`).
  3. *Dropping `--read-only` or running sandboxes as `root` to fix `/workspace` permissions:* **Not taken** because it destroys core sandbox containment (`TC-MAL-07`).
  4. *Keeping `raw_sock.shutdown(1)` and reading `stdin` until EOF:* **Not taken** because HAProxy/`docker-socket-proxy` reliably terminates upgraded attach stream reads on client TCP half-close.
  5. *Using SQLAlchemy `after_soft_rollback` instead of `after_rollback`:* **Not taken** because `after_soft_rollback` also fires on nested savepoint rollbacks, which would erroneously drop unrelated outer-transaction pushes; `after_rollback` correctly targets root transaction rollbacks (and callers always invoke `schedule_redis_lpush` after `db.flush()`).
- **Trade-offs / Risks:** `schedule_redis_lpush` requires an active SQLAlchemy transaction (documented in docstring; callers call `db.flush()` first). If Redis is briefly unreachable at `after_commit`, the failure is logged and existing DB sweep loops recover the job.
- **Files Affected:** [runner/app/container_spec.py](file:///d:/CodegradeAi/runner/app/container_spec.py), [runner/app/sandbox.py](file:///d:/CodegradeAi/runner/app/sandbox.py), [runner/sandboxes/run.sh](file:///d:/CodegradeAi/runner/sandboxes/run.sh), [runner/sandboxes/java/Dockerfile](file:///d:/CodegradeAi/runner/sandboxes/java/Dockerfile), [runner/tests/test_sandbox_unit.py](file:///d:/CodegradeAi/runner/tests/test_sandbox_unit.py), [backend/app/db/session.py](file:///d:/CodegradeAi/backend/app/db/session.py), [backend/app/services/email_service.py](file:///d:/CodegradeAi/backend/app/services/email_service.py), [backend/app/services/judge_worker.py](file:///d:/CodegradeAi/backend/app/services/judge_worker.py), [backend/tests/test_pre_phase4_hardening.py](file:///d:/CodegradeAi/backend/tests/test_pre_phase4_hardening.py), [frontend/package-lock.json](file:///d:/CodegradeAi/frontend/package-lock.json).

---

### ADR-031: Phase 5 AI Second Judge, Prompt Isolation & Reference-Verified Test Assistant
- **Status:** `ACCEPTED`
- **Date:** 2026-12-30
- **Phase:** Phase 5
- **Decided By:** Senior Engineering Security & AI Architecture
- **Context:** Phase 5 requires an LLM-based AI Second Judge, an AI Test Case Assistant, and optional rate-limited student hints — with versioned CLEAR prompts, strict JSON schema validation, zero PII / zero hidden test leakage, prompt-injection defense, bounded retries with `UNAVAILABLE` fallback, and isolated background execution that never blocks deterministic judging.
- **Step / Action Taken:**
  1. Added versioned CLEAR prompt templates under `backend/prompts/{ai_judge,testcase_assistant,student_hint}/v1.md` (inside the `./backend` Docker build context so both `backend` and `worker` bundle them without extra volume mounts).
  2. Added `AIEvaluation` and `AIHintLog` tables + `submissions.flagged_for_review` / `flag_reason` in migration `0005_phase5_ai_judge.py`.
  3. Built `llm_client.py` supporting `mock`, `openai`, `openai_compatible`, and `gemini` via `httpx` (zero extra heavy SDKs), defaulting to deterministic `mock` so tests/offline demos make zero live API calls.
  4. Built `ai_judge_service.py` with strict `AIJudgeOutput` (`extra="forbid"`), minimized PII-free / hidden-test-free payload, randomized XML nonce wrapper (`<untrusted_student_code nonce="...">`) escaping closing-tag breakouts, bounded retries, `UNAVAILABLE` fallback (preserving deterministic verdict + flagging review), `ai_enabled` kill-switch (`SKIPPED`), and Exec-vs-AI disagreement flagging.
  5. Built `ai_testcase_assistant.py` where the LLM proposes `stdin_input` **only** and authoritative `expected_output` is computed strictly by running the teacher's verified reference solution in the isolated sandbox (`call_runner`).
  6. Wired `AI_QUEUE_KEY` onto an isolated 2-thread `ai_pool` in `worker/main.py` using post-commit `schedule_redis_lpush`, plus Teacher/Student UI controls (`AITestCaseAssistantPanel`, AI evaluation inspection/retry in `/teacher/tests/[id]`, and logged 2-hint-max drawer in `/student/tests/[id]/solve`).
- **Reason Behind the Decision (Why Taken):** Keeps untrusted student code isolated from prompt instructions, prevents hallucinated expected test outputs, protects student PII and hidden tests from leaving the server, guarantees deterministic grading resilience during LLM outages, and isolates slow HTTP LLM calls from judge and email worker threads.
- **Alternatives & Actions Not Taken (and Why Rejected):**
  1. *Adding heavy `openai` / `google-genai` / `langchain` SDK dependencies:* **Not taken** because `httpx` is already installed and handles OpenAI-compatible + Gemini REST JSON endpoints cleanly with smaller Docker images and zero SDK churn.
  2. *Trusting LLM-generated `expected_output` values for test cases:* **Not taken** because LLMs frequently hallucinate arithmetic or edge outputs; executing the verified reference solution guarantees exact outputs.
  3. *Running AI evaluation synchronously inside `judge_pool`:* **Not taken** because slow LLM timeouts (`15s × 3`) would block deterministic sandbox judging and degrade exam latency.
  4. *Storing prompts outside `backend/` build context:* **Not taken** because `docker-compose.yml` builds `backend` and `worker` from `./backend`.
- **Trade-offs / Risks:** `mock` provider uses regex/heuristic checks for offline/CI verification; production deployments configure `LLM_PROVIDER` (`openai`, `openai_compatible`, or `gemini`) + `LLM_API_KEY`. Prompt evolution (`v1 -> v2 -> v3`) benchmarked against a live LLM belongs in the Responsible AI study (Phase 10).
- **Files Affected:** [backend/prompts/](file:///d:/CodegradeAi/backend/prompts/ai_judge/v1.md), [backend/alembic/versions/0005_phase5_ai_judge.py](file:///d:/CodegradeAi/backend/alembic/versions/0005_phase5_ai_judge.py), [backend/app/models/ai.py](file:///d:/CodegradeAi/backend/app/models/ai.py), [backend/app/schemas/ai.py](file:///d:/CodegradeAi/backend/app/schemas/ai.py), [backend/app/services/llm_client.py](file:///d:/CodegradeAi/backend/app/services/llm_client.py), [backend/app/services/ai_judge_service.py](file:///d:/CodegradeAi/backend/app/services/ai_judge_service.py), [backend/app/services/ai_testcase_assistant.py](file:///d:/CodegradeAi/backend/app/services/ai_testcase_assistant.py), [backend/app/api/problems/ai_assistant.py](file:///d:/CodegradeAi/backend/app/api/problems/ai_assistant.py), [backend/app/api/tests/staff_routes.py](file:///d:/CodegradeAi/backend/app/api/tests/staff_routes.py), [backend/app/api/tests/student_routes.py](file:///d:/CodegradeAi/backend/app/api/tests/student_routes.py), [backend/app/services/judge_worker.py](file:///d:/CodegradeAi/backend/app/services/judge_worker.py), [backend/app/worker/main.py](file:///d:/CodegradeAi/backend/app/worker/main.py), [frontend/src/components/teacher/problem-editor/AITestCaseAssistantPanel.tsx](file:///d:/CodegradeAi/frontend/src/components/teacher/problem-editor/AITestCaseAssistantPanel.tsx), [frontend/src/app/teacher/tests/[id]/page.tsx](file:///d:/CodegradeAi/frontend/src/app/teacher/tests/[id]/page.tsx), [frontend/src/app/student/tests/[id]/solve/page.tsx](file:///d:/CodegradeAi/frontend/src/app/student/tests/[id]/solve/page.tsx).

---

## Template for Future Decisions

```markdown
### ADR-XXX: [Short Decision Title]
- **Status:** `PROPOSED` | `ACCEPTED` | `SUPERSEDED by ADR-YYY`
- **Date:** `YYYY-MM-DD`
- **Phase:** `Phase X`
- **Decided By:** `[AI Tool / Member A / Member B]`
- **Context:** `[What problem, bug, or requirement triggered this decision?]`
- **Step / Action Taken:** `[Exact technical step, code change, or architectural action executed]`
- **Reason Behind the Decision (Why Taken):** `[Why this step best satisfies security, correctness, maintainability, and course requirements]`
- **Alternatives & Actions Not Taken (and Why Rejected):**
  1. *[Alternative 1]:* **Not taken** because `[exact technical, security, or maintainability reason]`.
  2. *[Alternative 2]:* **Not taken** because `[exact reason]`.
- **Trade-offs / Risks:** `[Downsides, assumptions, or follow-up work]`
- **Files Affected:** `[List of relative links]`
```
