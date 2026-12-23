# AI & Architecture Decision Log (`DECISIONS.md`)

**Project:** CodeGrade AI — Online Code Judge Platform  
**Purpose:** Central, chronological record of all significant architectural, technology, security, database, frontend, and AI-engineering decisions proposed or made with AI assistance and verified by the team.

> [!IMPORTANT]
> **Continuous Update Rule:** Every time an AI interaction or pull request introduces or changes an architectural choice, library, security boundary, database pattern, or workflow rule, add or supersede an `ADR-XXX` entry here and update [docs/AI_USAGE_LOG.md](file:///d:/CodegradeAi/docs/AI_USAGE_LOG.md) and [docs/FEATURES.md](file:///d:/CodegradeAi/docs/FEATURES.md).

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

## Template for Future Decisions

```markdown
### ADR-XXX: [Short Decision Title]
- **Status:** `PROPOSED` | `ACCEPTED` | `SUPERSEDED by ADR-YYY`
- **Date:** `YYYY-MM-DD`
- **Phase:** `Phase X`
- **Decided By:** `[AI Tool / Member A / Member B]`
- **Context:** `[What problem or requirement forced this decision?]`
- **Options Considered:**
  1. `[Option 1]`
  2. `[Option 2]`
- **Decision:** `[Exact choice made]`
- **Rationale:** `[Why this option best satisfies security, performance, and course rules]`
- **Trade-offs / Risks:** `[Downsides, assumptions, or follow-up work]`
- **Files Affected:** `[List of relative links]`
```
