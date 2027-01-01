# CodeGrade AI — Containerized Online Code Judge & AI Assessment Platform

A complete, self-hosted online coding judge and exam platform built for **AI-Driven Software Development**. Teachers publish verified coding problems with public and hidden test cases, students solve timed assessments in a browser-based split-pane IDE, an **isolated Docker sandbox engine** grades code deterministically against test cases, and an **AI Second Judge** evaluates algorithmic quality, complexity, and academic honesty under full **teacher final authority**.

---

## Project Documentation Index

| Document | Purpose |
| :--- | :--- |
| [PROJECT_PLAN.md](file:///d:/CodegradeAi/PROJECT_PLAN.md) | Master 11-phase roadmap (`Phase 0` – `Phase 10`), requirements checklist, and 2-student work split |
| [docs/PRD.md](file:///d:/CodegradeAi/docs/PRD.md) | Complete Product Requirements Document (personas, FRs, NFRs, scoring formulas, state machines, UI map) |
| [docs/FEATURES.md](file:///d:/CodegradeAi/docs/FEATURES.md) | Extracted feature matrix (`FEAT-001`–`FEAT-1009`) tracking implementation status, endpoints, UI routes & tests |
| [docs/DECISIONS.md](file:///d:/CodegradeAi/docs/DECISIONS.md) | AI & Architecture Decision Log (`ADR-001`+) capturing every design choice, rationale & trade-off |
| [docs/ARCHITECTURE_AND_SANDBOX.md](file:///d:/CodegradeAi/docs/ARCHITECTURE_AND_SANDBOX.md) | Container network isolation, Docker socket risk & mitigation, sandbox flags, ER database schema |
| [docs/PROMPT_ENGINEERING_SPEC.md](file:///d:/CodegradeAi/docs/PROMPT_ENGINEERING_SPEC.md) | CLEAR prompt design, strict JSON validation schemas, prompt-injection defense, fallback state machine |
| [docs/TEST_CASE_DOCUMENT.md](file:///d:/CodegradeAi/docs/TEST_CASE_DOCUMENT.md) | Mandatory Section 6 test matrix (Unit, RBAC, Hidden-Leak, Verdicts, Malicious, Mocked AI, E2E, ZAP, 50-User Sim) |
| [docs/AI_USAGE_LOG.md](file:///d:/CodegradeAi/docs/AI_USAGE_LOG.md) | Mandatory Section 7 running AI interaction log, 5+ AI bug case studies, 2-tool comparison, prompt evolution |
| [docs/RESPONSIBLE_AI_AND_SECURITY_REPORT.md](file:///d:/CodegradeAi/docs/RESPONSIBLE_AI_AND_SECURITY_REPORT.md) | Mandatory Section 8 report structure (fairness study, privacy, oversight, sandbox threat model, ZAP audit) |
| [CONTRIBUTING.md](file:///d:/CodegradeAi/CONTRIBUTING.md) | Two-student Git branching, commit standards, and mandatory living-documentation sync rules |

---

## Current Build Status (Locked Stack)

- **Stack:** **FastAPI** (Python) + **PostgreSQL 16** (SQLAlchemy 2.0 + Alembic + `psycopg` v3) + **Redis 7** + **Next.js 15** (App Router, TypeScript, **Tailwind CSS v4**) + **Isolated Runner** + **Mailpit**.
- **Completed Phases:**
  - **Phase 0 (`DONE`):** 8-service `docker-compose.yml` topology across isolated networks (`frontend_net`, `backend_net`, internal `runner_net`), multi-stage non-root Dockerfiles + `.dockerignore`s, `.env.example`, `/health` readiness probes, and `runner` skeleton — **verified live via `docker compose up --build -d`**.
  - **Phase 1 (`DONE`):** PostgreSQL schema + live `alembic upgrade head` (`0001_phase1_core`), Argon2id auth, separate Admin login portal, brute-force lockout, verification/reset/invite email workflows, Admin portal (Users + CSV Import, Settings, Audit Logs, Email Logs, System Monitor), background email worker, runtime Next.js API proxy, and `--essentials` seeder.
  - **Phase 2 (`DONE`):** Prebuilt Python/C/C++/Java/Node runtime images (`runner/sandboxes/`), isolated ephemeral Docker runner (`POST /execute` + `X-Runner-Token` auth + double length-prefixed stdin framing without `shutdown(1)` + `3<&-` compile FD close + `tmpfs rw,exec,nosuid,nodev,size=32m,uid=10001,gid=10001,mode=0700`), 4 output comparators (with `isfinite` float guard), 8-verdict mapper + hidden-stderr redactor, Alembic `0002_phase2_submissions`, atomic judge worker (`IE` auto-retry + stuck-job reaper), post-commit Redis outbox hook, and live Admin judging queue monitor — **verified live across all 5 languages + malicious probes (`TLE`/`MLE`/`OLE`/fork/net/ro/compile-FD)**.
  - **Phase 3 (`DONE`):** Problem bank, test cases (ZIP/JSON/CSV bulk import with Zip-Slip guards), reference-solution verification gate, auto-revert `PUBLISHED`->`DRAFT` on execution edits, strict student hidden-test isolation, modular 4-tab Teacher Editor UI, and Admin Read-Only Problems UI.
  - **Phase 4 (`DONE`):** Timed tests (`0004_phase4_tests_and_ide`), enrollment gate, server-authoritative deadline, auto-submit worker, non-persisted public/custom `Run` (`_RUN_SEMAPHORE`), locked queued `Submit` (`409` in-flight guard, zero hidden leak), Monaco Split-Pane Solve IDE (synced `frontend/package-lock.json` built cleanly in Docker), integrity disclosure & telemetry, and `/admin/tests` overview.
  - **Phase 5 (`DONE`):** Versioned CLEAR prompts (`backend/prompts/`), migration `0005_phase5_ai_judge` (`ai_evaluations`, `ai_hint_logs`, `flagged_for_review`), `httpx` LLM client (`mock`/`openai`/`openai_compatible`/`gemini`), strict JSON schema validators, randomized nonce prompt-injection isolation, `UNAVAILABLE` fallback, reference-verified AI Test Case Assistant, isolated 2-thread `ai_pool` worker, Teacher AI details/retry UI, and rate-limited logged Student AI hints.
  - **Verification:** Live Docker Compose stack verified (`http://localhost:3000/health` `200 OK`, Alembic `0001 -> 0005`, `--essentials` seed, Mailpit `8025` live, zero Docker socket in `backend`/`worker`, Next.js 15 production build clean); `runner` `ruff` clean & `pytest` 9/9 passed; `backend` `ruff` clean & `pytest` 53/53 passed (zero live LLM calls). *(Next: Phase 6 — Hybrid Scoring, Teacher Review, Analytics & Gradebook Export.)*
- **Living Docs Sync Policy:** Every change must keep [docs/FEATURES.md](file:///d:/CodegradeAi/docs/FEATURES.md), [docs/DECISIONS.md](file:///d:/CodegradeAi/docs/DECISIONS.md), [docs/AI_USAGE_LOG.md](file:///d:/CodegradeAi/docs/AI_USAGE_LOG.md), and [docs/TEST_CASE_DOCUMENT.md](file:///d:/CodegradeAi/docs/TEST_CASE_DOCUMENT.md) synchronized. See [CONTRIBUTING.md](file:///d:/CodegradeAi/CONTRIBUTING.md).

---

## Core Capabilities

- **Three Server-Enforced Roles:** Dedicated Admin portal (`/admin/login`), Teacher/Judge authoring & moderation suite, and Student timed solve IDE.
- **Self-Hosted Ephemeral Sandbox Runner:** Runs Python + compiled languages (C/C++, Java, JavaScript) inside disposable `--network=none`, `--read-only`, `--cap-drop=ALL`, non-root containers with CPU, memory, PID, compile, and output limits—while keeping `/var/run/docker.sock` completely inaccessible to the web application.
- **Zero Hidden Test Leakage:** Hidden test inputs and expected outputs never leave the server—never sent to the browser, never mounted inside the execution sandbox (`stdin` pipe + outside comparison), and never sent to the LLM provider.
- **AI Second Judge & AI Test Case Assistant:** Versioned CLEAR prompts with strict JSON schema validation, hardcoded-output & prompt-injection detection, automatic disagreement flagging, graceful offline fallback, and reference-solution-verified edge-case generation.
- **Single-Command Docker Compose Stack:** PostgreSQL (named volume), Redis Queue, Web/API (multi-stage non-root), Background Workers, Isolated Sandbox Runner, and Mailpit dev mail catcher.

---

## Quick Start (Target Setup Workflow)

> *Note: Implementation proceeds through Phases 0–10 in [PROJECT_PLAN.md](file:///d:/CodegradeAi/PROJECT_PLAN.md). Once Phase 0+ services are scaffolded, the platform runs end-to-end with the commands below.*

### Prerequisites
- **Docker Desktop** (or Docker Engine + Docker Compose v2). *Nothing else is required on the host machine.*

### 1. Configure Environment Variables
```bash
cp .env.example .env
# Set ADMIN_EMAIL, ADMIN_PASSWORD, SESSION_SECRET, and optional LLM_API_KEY in .env
```

### 2. Start the Entire Platform
```bash
docker compose up --build -d
```

### 3. Run Explicit Database Migrations
```bash
docker compose exec backend alembic upgrade head
```

### 4. Seed the Database (Idempotent)
```bash
# Seed essentials only (Admin account from env vars + default platform settings):
docker compose exec backend python -m app.cli.seed --essentials

# Seed full demo dataset (Admin, 2+ Judges, 10+ Students, 10 verified problems with 2+ public & 8+ hidden tests each, active timed test, and sample submissions — Phase 7):
docker compose exec backend python -m app.cli.seed --demo
```

### 5. Local Service Endpoints
- **Student & Teacher Web App (Next.js):** `http://localhost:3000`
- **Admin Login Portal:** `http://localhost:3000/admin/login`
- **FastAPI Direct Docs (Dev only):** `http://localhost:8000/api/docs`
- **Health Check (DB + Queue + Runner):** `http://localhost:3000/health`
- **Mailpit Web UI (Captured Emails):** `http://localhost:8025`

---

## Running Automated Tests & 50-User Simulation

All mandatory test suites run inside containers:

```bash
# Backend Unit, API/RBAC, Auth, CSV Import, Email & Seed tests + >=70% coverage report
docker compose exec backend pytest --cov=app --cov-report=term-missing

# Isolated Runner Health & Sandbox Containment Suite
docker compose exec runner pytest

# Frontend Lint & Production Build Check
docker compose exec frontend npm run lint

# End-to-End Browser Journey (Playwright — Phase 8)
docker compose --profile test run --rm e2e

# 50-Concurrent-User Simulation & Correctness Verification (<10s median verdict check — Phase 8)
docker compose --profile sim run --rm simulator --users 50
```
