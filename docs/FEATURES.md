# Extracted Features Matrix & Implementation Tracker

**Project:** CodeGrade AI — Online Code Judge Platform  
**Stack:** FastAPI (Python) + PostgreSQL 16 + Redis 7 + Next.js 15 (App Router, TypeScript, Tailwind CSS v4) + Isolated Docker Runner + Mailpit  
**Last Synced:** 2026-12-29 (Phase 4 Timed Tests, Solve IDE & Integrity Monitoring Implemented)

> [!IMPORTANT]
> **Continuous Maintenance Rule:** Whenever any feature is added, modified, or verified, update its `Status` and `Code / Endpoints / UI Routes / Tests` column in this file in the same commit or PR.

---

## 1. Overall Phase Progress Summary

| Phase | Scope | Status | Key Deliverables | Verification Summary |
| :---: | :--- | :---: | :--- | :--- |
| **Phase 0** | DevOps, Compose Topology & Isolated Runner Skeleton | `DONE` | `docker-compose.yml`, `.dockerignore`s, multi-stage non-root `Dockerfile`s, `docker-socket-proxy`, `.env.example`, `runner /health`, `/health` | Live `docker compose up --build -d` verified (all 8 containers running/healthy); zero Docker socket on `backend`/`worker`; `runner` `ruff` clean & `pytest` 9/9 passed |
| **Phase 1** | PostgreSQL Schema, Auth, RBAC, Admin Portal & Email Outbox | `DONE` | Alembic `0001_phase1_core`, Argon2id auth, separate `/admin/login`, lockout, CSV import, settings/audit/email logs, background worker, Next.js 15 UI + runtime proxy (modular `api/auth/`, `api/admin/`, modal components) | Live PostgreSQL `alembic upgrade head` verified; `http://localhost:3000/health` `200 OK`; `/api/auth/me` proxy verified; `ruff` clean; Next.js `lint` + `build` passed; `--essentials` seed pending `ADMIN_PASSWORD` digit update in user's `.env` |
| **Phase 2** | Sandboxed Code Execution Engine & Queue Workers | `PARTIAL` | Prebuilt Python/C/C++/Java/Node images (auto-built via Compose `sandbox-*` services), modular runner (`container_spec`/`stream_io`/`sandbox` + post-marker `TLE` timing), 4 comparators, 8 verdicts, hidden-stderr redactor, Alembic `0002_phase2_submissions`, concurrent `JUDGE_QUEUE_KEY` worker pool (`ThreadPoolExecutor` + `BoundedSemaphore`) + `IE` retry + stuck-job reaper, live Admin queue monitor | `backend` `ruff` clean & `pytest` 39/39 passed (86% coverage); `runner` `ruff` clean & `pytest` 9/9 passed; `alembic upgrade head` (`0003`) verified; live sandbox image build & containment matrix pending host `C:` disk recovery / Docker Desktop restart |
| **Phase 3** | Problem Bank, Test Cases & Reference Verification | `DONE` | Alembic `0003_phase3_problems`, modular `api/problems/` (`helpers`/`bank`/`cases`/`verification`) with SQL `GROUP BY` case-count pagination, bounded uploads, auto-revert `PUBLISHED`->`DRAFT` on edits, ZIP/JSON/CSV bulk parser, modular 4-tab Teacher Editor UI, Admin Read-Only Problems UI | `alembic upgrade head` (`0003`) verified; `ruff` clean; `backend` `pytest` 35/35 passed (88% coverage); Next.js `lint` + `build` (22 routes) passed |
| **Phase 4** | Timed Tests, Student Solve IDE & Integrity Monitoring | `IMPLEMENTED` | Alembic `0004_phase4_tests_and_ide` (+ batch FKs on `submissions`/`submission_case_results`), modular `api/tests/` (`staff_routes`/`student_routes`/`helpers`), `test_service` (server-clock deadline, enrollment gate closing unreleased-problem peek, auto-submit worker), `Run` vs `Submit` (`409` in-flight lock, `max_runs_per_minute`, zero hidden leak), `TEST_ASSIGNED`/`SUBMISSION_RECEIVED` emails, Teacher Test Builder + Live Drafts/Integrity UI, Student Lobby + Disclosure + Monaco Split-Pane Solve IDE | Backend `pytest` + `ruff` + Alembic `0004` up/down/up verified; frontend `npm install` + `next build` pending Node/Docker environment |
| **Phase 5** | AI Second Judge, Test Case Assistant & Prompt Hardening | `PLANNED` | Versioned CLEAR prompts, JSON schema validation, hardcode/injection defense, fallback to `UNAVAILABLE`, reference-verified AI test generator | — |
| **Phase 6** | Hybrid Scoring, Teacher Review, Analytics & Emails | `PLANNED` | Weighted Exec+AI blend, disagreement auto-flag, rejudge, manual override, release gate, CSV export, analytics charts | — |
| **Phase 7** | Mandatory Full Database Seeding (`--demo`) | `PLANNED` | Idempotent seed for 10 full problems (`2+` public, `8+` hidden, starter code, reference solutions), 2+ judges, 10+ students, active test, sample submissions | — |
| **Phase 8** | Comprehensive Testing Suite & 50-User Load Simulation | `PLANNED` | Hidden-leak crawler, verdict & malicious suites, Playwright E2E, `>=70%` CI coverage gate, `N=50` concurrent simulation (`<10s` median verdict) | — |
| **Phase 9** | Security Hardening, OWASP ZAP Audit & CI/CD Pipeline | `PLANNED` | SQLi/XSS/CSRF/rate-limit verification, OWASP ZAP baseline, Trivy scan, GitHub Actions + AI PR step + main-only image publish | — |
| **Phase 10** | Responsible AI Report, Documentation & Live Demo | `PLANNED` | AI fairness experiments, 3–5 page Responsible AI & Security Report, finalized `AI_USAGE_LOG.md`, live malicious-submission demo | — |

---

## 2. Complete Extracted Feature Matrix (Sections 1–9)

### Domain 1: Platform, Containerization & Observability
| ID | Feature | Spec Ref | Role(s) | Phase | Status | Code / Endpoints / UI Routes / Tests |
| :--- | :--- | :---: | :--- | :---: | :---: | :--- |
| `FEAT-001` | Single-command `docker compose up` stack (PostgreSQL, Redis, Web, Backend, Worker, Runner, Socket Proxy, Mailpit) | Sec 1, 5 | All | 0 | `IMPLEMENTED` | [docker-compose.yml](file:///d:/CodegradeAi/docker-compose.yml), [.env.example](file:///d:/CodegradeAi/.env.example) |
| `FEAT-002` | Multi-stage non-root Dockerfiles (`backend`, `runner`, `frontend`) | Sec 5 | System | 0 | `IMPLEMENTED` | [backend/Dockerfile](file:///d:/CodegradeAi/backend/Dockerfile), [runner/Dockerfile](file:///d:/CodegradeAi/runner/Dockerfile), [frontend/Dockerfile](file:///d:/CodegradeAi/frontend/Dockerfile) |
| `FEAT-003` | Docker socket isolation (`backend` & `worker` have zero `/var/run/docker.sock` access; isolated `runner` + `docker-socket-proxy` on internal `runner_net`) | Sec 3.4 | System | 0 | `IMPLEMENTED` | [docker-compose.yml](file:///d:/CodegradeAi/docker-compose.yml), [ARCHITECTURE_AND_SANDBOX.md](file:///d:/CodegradeAi/docs/ARCHITECTURE_AND_SANDBOX.md) |
| `FEAT-004` | Health endpoints reporting DB, Redis & Runner status (`/health/live`, `/health`, `/api/health`) | Sec 4 | System | 0 | `IMPLEMENTED` | [health.py](file:///d:/CodegradeAi/backend/app/api/health.py), [runner main.py](file:///d:/CodegradeAi/runner/app/main.py), [test_health.py](file:///d:/CodegradeAi/backend/tests/test_health.py) |
| `FEAT-005` | Structured JSON logging with request-ID correlation & security headers middleware | Sec 4 | System | 0–1 | `IMPLEMENTED` | [logging.py](file:///d:/CodegradeAi/backend/app/core/logging.py), [main.py](file:///d:/CodegradeAi/backend/app/main.py) |
| `FEAT-006` | Friendly 404, 500, and 403 error pages | Sec 4 | All | 1 | `IMPLEMENTED` | [not-found.tsx](file:///d:/CodegradeAi/frontend/src/app/not-found.tsx), [error.tsx](file:///d:/CodegradeAi/frontend/src/app/error.tsx), [forbidden/page.tsx](file:///d:/CodegradeAi/frontend/src/app/forbidden/page.tsx) |

### Domain 2: Authentication, Sessions & Security Controls
| ID | Feature | Spec Ref | Role(s) | Phase | Status | Code / Endpoints / UI Routes / Tests |
| :--- | :--- | :---: | :--- | :---: | :---: | :--- |
| `FEAT-101` | Argon2id password hashing & minimum strength validation | Sec 3.1 | All | 1 | `IMPLEMENTED` | [security.py](file:///d:/CodegradeAi/backend/app/core/security.py) |
| `FEAT-102` | Separate Admin login portal (`/admin/login`) vs Student/Teacher login (`/login`) with cross-portal blocking | Sec 2, 3.1 | Admin / Teacher / Student | 1 | `IMPLEMENTED` | `POST /api/auth/login`, `POST /api/auth/admin/login`, [admin/login/page.tsx](file:///d:/CodegradeAi/frontend/src/app/admin/login/page.tsx), [login/page.tsx](file:///d:/CodegradeAi/frontend/src/app/login/page.tsx), [test_auth.py](file:///d:/CodegradeAi/backend/tests/test_auth.py) |
| `FEAT-103` | Student self-registration & email verification (`EMAIL_VERIFY` token + resend flow) | Sec 2, 3.1 | Student | 1 | `IMPLEMENTED` | `POST /api/auth/register`, `POST /api/auth/verify-email`, `POST /api/auth/resend-verification`, [register/page.tsx](file:///d:/CodegradeAi/frontend/src/app/register/page.tsx), [verify-email/page.tsx](file:///d:/CodegradeAi/frontend/src/app/verify-email/page.tsx) |
| `FEAT-104` | Invited account activation (`ACCOUNT_INVITE` token) | Sec 2, 3.1 | Teacher / Student | 1 | `IMPLEMENTED` | `POST /api/auth/accept-invite`, [accept-invite/page.tsx](file:///d:/CodegradeAi/frontend/src/app/accept-invite/page.tsx) |
| `FEAT-105` | Forgot & reset password flow (1h single-use token; revokes all active sessions on reset) | Sec 3.1 | All | 1 | `IMPLEMENTED` | `POST /api/auth/forgot-password`, `POST /api/auth/reset-password`, [forgot-password/page.tsx](file:///d:/CodegradeAi/frontend/src/app/forgot-password/page.tsx), [reset-password/page.tsx](file:///d:/CodegradeAi/frontend/src/app/reset-password/page.tsx) |
| `FEAT-106` | HTTP-only `cg_session` cookies, session DB revocation, & `X-CSRF-Token` validation on mutations | Sec 3.1, 4 | All | 1 | `IMPLEMENTED` | [deps.py](file:///d:/CodegradeAi/backend/app/api/deps.py), [api.ts](file:///d:/CodegradeAi/frontend/src/lib/api.ts), `POST /api/auth/logout`, `GET /api/auth/me` |
| `FEAT-107` | IP rate limiting & account lockout (`423 Locked` after repeated failed logins) | Sec 3.1 | All | 1 | `IMPLEMENTED` | [rate_limit.py](file:///d:/CodegradeAi/backend/app/core/rate_limit.py), [api/auth/](file:///d:/CodegradeAi/backend/app/api/auth/__init__.py), [test_auth.py](file:///d:/CodegradeAi/backend/tests/test_auth.py) |
| `FEAT-108` | Server-enforced RBAC (`require_roles`) across every API route | Sec 2, 4 | All | 1 | `IMPLEMENTED` | [deps.py](file:///d:/CodegradeAi/backend/app/api/deps.py), [test_admin_users_csv.py](file:///d:/CodegradeAi/backend/tests/test_admin_users_csv.py) |
| `FEAT-109` | Role-guarded Teacher & Student dashboard shells (ready for Phases 3–6 modules) | Sec 2 | Teacher / Student | 1 | `PARTIAL` | [teacher/page.tsx](file:///d:/CodegradeAi/frontend/src/app/teacher/page.tsx), [student/page.tsx](file:///d:/CodegradeAi/frontend/src/app/student/page.tsx) |

### Domain 3: Admin Portal & System Governance
| ID | Feature | Spec Ref | Role(s) | Phase | Status | Code / Endpoints / UI Routes / Tests |
| :--- | :--- | :---: | :--- | :---: | :---: | :--- |
| `FEAT-201` | Create, edit, activate/deactivate, and delete Teacher, Student & Admin accounts (with self/last-admin guards) | Sec 2 | Admin | 1 | `IMPLEMENTED` | `GET/POST /api/admin/users`, `PATCH/DELETE /api/admin/users/{id}`, [admin/(protected)/users/page.tsx](file:///d:/CodegradeAi/frontend/src/app/admin/(protected)/users/page.tsx) |
| `FEAT-202` | Bulk student import from CSV (`email,full_name[,password]`) with row-by-row summary & background invites | Sec 2 | Admin | 1 | `IMPLEMENTED` | `POST /api/admin/users/import-csv`, [test_admin_users_csv.py](file:///d:/CodegradeAi/backend/tests/test_admin_users_csv.py) |
| `FEAT-203` | Platform settings (enabled languages, max CPU time & RAM caps, runs/min, AI kill-switch, SMTP config) | Sec 2 | Admin | 1 | `IMPLEMENTED` | `GET/PATCH /api/admin/settings`, [admin/(protected)/settings/page.tsx](file:///d:/CodegradeAi/frontend/src/app/admin/(protected)/settings/page.tsx) |
| `FEAT-204` | Audit log viewer (logins, lockouts, account changes, settings updates; extensible for overrides/releases/rejudges) | Sec 2 | Admin | 1 | `IMPLEMENTED` | `GET /api/admin/audit-logs`, [audit_service.py](file:///d:/CodegradeAi/backend/app/services/audit_service.py), [admin/(protected)/audit-logs/page.tsx](file:///d:/CodegradeAi/frontend/src/app/admin/(protected)/audit-logs/page.tsx) |
| `FEAT-205` | Email delivery log viewer & manual retry trigger | Sec 3.7 | Admin | 1 | `IMPLEMENTED` | `GET /api/admin/email-logs`, `POST /api/admin/email-logs/{id}/retry`, [admin/(protected)/email-logs/page.tsx](file:///d:/CodegradeAi/frontend/src/app/admin/(protected)/email-logs/page.tsx) |
| `FEAT-206` | System monitor (DB/Redis/Runner health, worker heartbeats, user counts, email queue counts) | Sec 2 | Admin | 1 | `IMPLEMENTED` | `GET /api/admin/system/status`, [admin/(protected)/dashboard/page.tsx](file:///d:/CodegradeAi/frontend/src/app/admin/(protected)/dashboard/page.tsx) |
| `FEAT-207` | Live judging queue monitor counters (`queued`, `running`, `failed` submissions) | Sec 2 | Admin | 2 | `IMPLEMENTED` | Wired to `submissions` table in [admin/system.py](file:///d:/CodegradeAi/backend/app/api/admin/system.py) & [dashboard/page.tsx](file:///d:/CodegradeAi/frontend/src/app/admin/(protected)/dashboard/page.tsx); tested in [test_judge_worker.py](file:///d:/CodegradeAi/backend/tests/test_judge_worker.py) |
| `FEAT-208` | Admin global read-only overview of all problems, tests, and submissions | Sec 2 | Admin | 3–4 | `IMPLEMENTED` | Read-only APIs (`GET /api/problems`, `GET /api/tests`, `.../submissions`, `.../drafts`, `.../integrity-events`) + UI ([admin/problems/page.tsx](file:///d:/CodegradeAi/frontend/src/app/admin/(protected)/problems/page.tsx), [admin/tests/page.tsx](file:///d:/CodegradeAi/frontend/src/app/admin/(protected)/tests/page.tsx)) |

### Domain 4: Self-Hosted Sandboxed Code Execution Engine
| ID | Feature | Spec Ref | Role(s) | Phase | Status | Code / Endpoints / UI Routes / Tests |
| :--- | :--- | :---: | :--- | :---: | :---: | :--- |
| `FEAT-301` | Prebuilt language runtime images (Python 3.12 + C/C++ + Java 21 + JavaScript Node 20) auto-built via Compose | Sec 3.4, 5 | System | 2 | `IMPLEMENTED` | [docker-compose.yml](file:///d:/CodegradeAi/docker-compose.yml) (`sandbox-*` one-shot services), [runner/sandboxes/](file:///d:/CodegradeAi/runner/sandboxes/build.sh), [.gitattributes](file:///d:/CodegradeAi/.gitattributes), [runner/app/languages.py](file:///d:/CodegradeAi/runner/app/languages.py) (live build blocked by host `C:` 0 GB free) |
| `FEAT-302` | Ephemeral sandbox execution (`--network none`, non-root UID, `--read-only` + `tmpfs rw,nosuid,nodev`, `--cap-drop=ALL`, PID/CPU/RAM/output/compile limits, forced cleanup) | Sec 3.4 | System | 2 | `PARTIAL` | Implemented & unit-tested in [runner/app/sandbox.py](file:///d:/CodegradeAi/runner/app/sandbox.py), [runner/app/main.py](file:///d:/CodegradeAi/runner/app/main.py), [test_sandbox_unit.py](file:///d:/CodegradeAi/runner/tests/test_sandbox_unit.py); live malicious container suite pending Docker Engine |
| `FEAT-303` | `stdin` piping & outside-sandbox output comparison (zero test files inside container) | Sec 3.2, 3.4 | System | 2 | `IMPLEMENTED` | [runner/sandboxes/run.sh](file:///d:/CodegradeAi/runner/sandboxes/run.sh), [runner_client.py](file:///d:/CodegradeAi/backend/app/services/runner_client.py), [test_runner_client.py](file:///d:/CodegradeAi/backend/tests/test_runner_client.py) |
| `FEAT-304` | 4 output comparison modes (`IGNORE_TRAILING_WHITESPACE`, `EXACT`, `TOKEN`, `FLOAT_TOLERANCE`) | Sec 3.2 | System | 2 | `IMPLEMENTED` | [comparators.py](file:///d:/CodegradeAi/backend/app/services/comparators.py), [test_comparators.py](file:///d:/CodegradeAi/backend/tests/test_comparators.py) |
| `FEAT-305` | 8 verdicts (`AC`, `WA`, `CE`, `RE`, `TLE`, `MLE`, `OLE`, `IE` with auto-retry) | Sec 3.4 | System | 2 | `IMPLEMENTED` | [verdict_service.py](file:///d:/CodegradeAi/backend/app/services/verdict_service.py), [test_verdict_service.py](file:///d:/CodegradeAi/backend/tests/test_verdict_service.py) |
| `FEAT-306` | Configurable worker concurrency (`ThreadPoolExecutor` + `BoundedSemaphore`), `JUDGE_QUEUE_KEY` consumer, DB sweep, stuck-job recovery & crash resilience | Sec 3.4 | System | 2 | `IMPLEMENTED` | [judge_worker.py](file:///d:/CodegradeAi/backend/app/services/judge_worker.py), [worker/main.py](file:///d:/CodegradeAi/backend/app/worker/main.py), [test_judge_worker.py](file:///d:/CodegradeAi/backend/tests/test_judge_worker.py) |
| `FEAT-307` | Per-problem judge setting: stop on first fail vs run all test cases | Sec 3.4 | Teacher | 2–3 | `IMPLEMENTED` | Supported in runner/verdict/problem schema & modular Teacher authoring UI ([api/problems/](file:///d:/CodegradeAi/backend/app/api/problems/__init__.py), [StatementTab.tsx](file:///d:/CodegradeAi/frontend/src/components/teacher/problem-editor/StatementTab.tsx)) |

### Domain 5: Problem Bank, Test Cases & Reference Gate
| ID | Feature | Spec Ref | Role(s) | Phase | Status | Code / Endpoints / UI Routes / Tests |
| :--- | :--- | :---: | :--- | :---: | :---: | :--- |
| `FEAT-401` | Problem CRUD & lifecycle (`DRAFT`, `PUBLISHED`, `ARCHIVED`) with Markdown statement, I/O format, constraints, difficulty, tags, limits, marks, starter code | Sec 3.2 | Teacher | 3 | `IMPLEMENTED` | [problem.py](file:///d:/CodegradeAi/backend/app/models/problem.py), [0003_phase3_problems.py](file:///d:/CodegradeAi/backend/alembic/versions/0003_phase3_problems.py), [api/problems/](file:///d:/CodegradeAi/backend/app/api/problems/__init__.py), [teacher/problems/](file:///d:/CodegradeAi/frontend/src/app/teacher/problems/page.tsx) |
| `FEAT-402` | Public examples (`>=2`) & Hidden test cases (`>=8`) with per-case weights and public-score inclusion toggle | Sec 3.2 | Teacher | 3 | `IMPLEMENTED` | [api/problems/cases.py](file:///d:/CodegradeAi/backend/app/api/problems/cases.py), [problem_service.py](file:///d:/CodegradeAi/backend/app/services/problem_service.py), [test_problems.py](file:///d:/CodegradeAi/backend/tests/test_problems.py) |
| `FEAT-403` | Strict server-side hidden-test isolation (DTO exclusion + redacted student runtime errors) | Sec 3.2, 6 | System | 3 | `IMPLEMENTED` | `StudentProblemDetailOut` & `get_public_test_cases()` (`WHERE is_public = True`), `GET /api/student/problems/{id}`, sentinel leak test in [test_problems.py](file:///d:/CodegradeAi/backend/tests/test_problems.py) |
| `FEAT-404` | Single & bulk test case upload (ZIP, JSON, CSV) | Sec 3.2 | Teacher | 3 | `IMPLEMENTED` | [testcase_import.py](file:///d:/CodegradeAi/backend/app/services/testcase_import.py) (Zip-Slip, symlink & 10 MB bomb guards), [test_testcase_import.py](file:///d:/CodegradeAi/backend/tests/test_testcase_import.py) |
| `FEAT-405` | Reference solution verification gate (must pass 100% of test cases within limits before publishing) | Sec 3.2 | Teacher | 3 | `IMPLEMENTED` | `verify_reference_solution` + `publish_problem` + auto-invalidation on edits in [problem_service.py](file:///d:/CodegradeAi/backend/app/services/problem_service.py), [test_problems.py](file:///d:/CodegradeAi/backend/tests/test_problems.py) |
| `FEAT-406` | Reusable question bank across multiple timed tests | Sec 3.2 | Teacher | 3 | `IMPLEMENTED` | `GET /api/problems`, [teacher/problems/page.tsx](file:///d:/CodegradeAi/frontend/src/app/teacher/problems/page.tsx), [admin/problems/page.tsx](file:///d:/CodegradeAi/frontend/src/app/admin/(protected)/problems/page.tsx) |

### Domain 6: Timed Tests, Student Solve IDE & Integrity Monitoring
| ID | Feature | Spec Ref | Role(s) | Phase | Status | Code / Endpoints / UI Routes / Tests |
| :--- | :--- | :---: | :--- | :---: | :---: | :--- |
| `FEAT-501` | Timed test creation (problems, open/close window, duration, allowed languages, max submissions, scoring mode, access code + optional password, student assignment) | Sec 2 | Teacher | 4 | `IMPLEMENTED` | [staff_routes.py](file:///d:/CodegradeAi/backend/app/api/tests/staff_routes.py), [teacher/tests/new/page.tsx](file:///d:/CodegradeAi/frontend/src/app/teacher/tests/new/page.tsx) |
| `FEAT-502` | Student test lobby, assigned tests list, and access-code (+ password) enrollment | Sec 2 | Student | 4 | `IMPLEMENTED` | `GET /api/student/tests`, `POST /api/student/tests/join`, [student/page.tsx](file:///d:/CodegradeAi/frontend/src/app/student/page.tsx) |
| `FEAT-503` | Split-pane Solve View (Markdown statement & examples vs Monaco/CodeMirror editor, language selector, problem status badges, server-clock timer) | Sec 3.3 | Student | 4 | `IMPLEMENTED` | [CodeEditor.tsx](file:///d:/CodegradeAi/frontend/src/components/CodeEditor.tsx), [solve/page.tsx](file:///d:/CodegradeAi/frontend/src/app/student/tests/[id]/solve/page.tsx) |
| `FEAT-504` | Run button (public test cases + custom `stdin` box with full I/O diff, time/memory & errors) | Sec 3.3 | Student | 4 | `IMPLEMENTED` | `POST /api/student/tests/{id}/problems/{pid}/run` in [student_routes.py](file:///d:/CodegradeAi/backend/app/api/tests/student_routes.py) |
| `FEAT-505` | Submit button (all cases, live `QUEUED -> RUNNING -> FINISHED` status, passed count; hidden failures show verdict only) | Sec 3.3 | Student | 4 | `IMPLEMENTED` | `POST .../submit`, `GET /api/student/submissions/{id}`, zero-leak `StudentCaseResultOut` |
| `FEAT-506` | Rate limits (runs/min, max submissions/problem, max 1 in-flight submission per student/problem) | Sec 3.3 | System | 4 | `IMPLEMENTED` | `rate_limiter` + `has_in_flight_submission()` (`409`) in [student_routes.py](file:///d:/CodegradeAi/backend/app/api/tests/student_routes.py), [test_phase4_tests_ide.py](file:///d:/CodegradeAi/backend/tests/test_phase4_tests_ide.py) |
| `FEAT-507` | Autosave per `(problem, language)`, teacher live draft inspection, and auto-submit on timer expiry | Sec 2, 3.3 | Student / Teacher | 4 | `IMPLEMENTED` | `PUT .../draft`, `GET /api/tests/{id}/drafts`, `auto_submit_expired_enrollments()` in [test_service.py](file:///d:/CodegradeAi/backend/app/services/test_service.py) |
| `FEAT-508` | Integrity monitoring (disclosed tracking of tab switches, blur, paste, fullscreen exit surfaced to teacher) | Sec 3.8 | Student / Teacher | 4 | `IMPLEMENTED` | Disclosure banner in [student/tests/[id]/page.tsx](file:///d:/CodegradeAi/frontend/src/app/student/tests/[id]/page.tsx), listeners in [solve/page.tsx](file:///d:/CodegradeAi/frontend/src/app/student/tests/[id]/solve/page.tsx), `GET/POST .../integrity-events` |

### Domain 7: AI Second Judge & AI Test Case Assistant
| ID | Feature | Spec Ref | Role(s) | Phase | Status | Code / Endpoints / UI Routes / Tests |
| :--- | :--- | :---: | :--- | :---: | :---: | :--- |
| `FEAT-601` | Versioned CLEAR + few-shot prompt templates in repository | Sec 3.6 | System | 5 | `PLANNED` | Spec in [PROMPT_ENGINEERING_SPEC.md](file:///d:/CodegradeAi/docs/PROMPT_ENGINEERING_SPEC.md) |
| `FEAT-602` | Background AI Judge (analyzes correctness, complexity, quality, hardcoding, ignored constraints, cheating; never receives hidden cases or student PII) | Sec 3.6 | System | 5 | `PLANNED` | — |
| `FEAT-603` | Strict JSON schema validation, bounded retries, and graceful fallback (`UNAVAILABLE` + 100% test-case score + review flag) | Sec 3.6 | System | 5 | `PLANNED` | — |
| `FEAT-604` | Prompt-injection resistance (`<untrusted_student_code>` delimiters & cheat flagging) | Sec 3.6 | System | 5 | `PLANNED` | — |
| `FEAT-605` | AI audit storage (`model_name`, `prompt_version`, `raw_response`) & global Admin AI toggle | Sec 3.6 | Admin / System | 5 | `PARTIAL` | Global `ai_enabled` toggle implemented in Phase 1 `PlatformSettings`; AI tables & worker arrive in Phase 5 |
| `FEAT-606` | AI Test Case Assistant (LLM proposes edge-case inputs; expected outputs generated strictly by running verified reference solution; teacher approval required) | Sec 3.6 | Teacher | 5 | `PLANNED` | — |
| `FEAT-607` | Optional rate-limited, logged student AI conceptual hints | Sec 3.6 | Student | 5 | `PLANNED` | — |

### Domain 8: Hybrid Scoring, Teacher Review & Analytics
| ID | Feature | Spec Ref | Role(s) | Phase | Status | Code / Endpoints / UI Routes / Tests |
| :--- | :--- | :---: | :--- | :---: | :---: | :--- |
| `FEAT-701` | Partial vs All-or-Nothing execution scoring, Best vs Last submission, and wrong-attempt penalty | Sec 3.5 | Teacher | 6 | `PLANNED` | — |
| `FEAT-702` | Configurable per-problem Execution vs AI weighting (e.g., 80/20 or 100/0) | Sec 3.5 | Teacher | 6 | `PLANNED` | — |
| `FEAT-703` | Automatic flagging of strong Execution vs AI disagreements (e.g., `AC` + hardcoding detected) | Sec 3.5 | Teacher | 6 | `PLANNED` | — |
| `FEAT-704` | Rejudge single submission or whole problem (audited) | Sec 2 | Teacher | 6 | `PLANNED` | — |
| `FEAT-705` | Manual score override & written teacher feedback (audited) | Sec 2, 3.5 | Teacher | 6 | `PLANNED` | — |
| `FEAT-706` | Manual result release gate, AI feedback visibility toggle, and optional leaderboard/standings | Sec 2, 3.5 | Teacher / Student | 6 | `PLANNED` | — |
| `FEAT-707` | Gradebook CSV export | Sec 2 | Teacher | 6 | `PLANNED` | — |
| `FEAT-708` | Per-test & per-problem analytics (acceptance rate, average score, score distribution, top verdicts) | Sec 3.5 | Teacher | 6 | `PLANNED` | — |

### Domain 9: Background Email System & Mailpit
| ID | Feature | Spec Ref | Role(s) | Phase | Status | Code / Endpoints / UI Routes / Tests |
| :--- | :--- | :---: | :--- | :---: | :---: | :--- |
| `FEAT-801` | Env-configured SMTP + Mailpit dev catcher container | Sec 3.7 | System | 0–1 | `IMPLEMENTED` | [docker-compose.yml](file:///d:/CodegradeAi/docker-compose.yml), [email_service.py](file:///d:/CodegradeAi/backend/app/services/email_service.py) |
| `FEAT-802` | Non-blocking background email worker with exponential retry & `email_logs` persistence | Sec 3.7 | System | 1 | `IMPLEMENTED` | [worker/main.py](file:///d:/CodegradeAi/backend/app/worker/main.py), [test_email_worker.py](file:///d:/CodegradeAi/backend/tests/test_email_worker.py) |
| `FEAT-803` | Auth email workflows active (`WELCOME_INVITE`, `EMAIL_VERIFICATION`, `PASSWORD_RESET`) | Sec 3.7 | All | 1 | `IMPLEMENTED` | [api/auth/](file:///d:/CodegradeAi/backend/app/api/auth/__init__.py), [api/admin/](file:///d:/CodegradeAi/backend/app/api/admin/__init__.py) |
| `FEAT-804` | Assessment email triggers (`TEST_ASSIGNED`, `SUBMISSION_RECEIVED`, `RESULTS_RELEASED`) | Sec 3.7 | Teacher / Student | 4, 6 | `PARTIAL` | `TEST_ASSIGNED` & `SUBMISSION_RECEIVED` wired in Phase 4 ([staff_routes.py](file:///d:/CodegradeAi/backend/app/api/tests/staff_routes.py), [student_routes.py](file:///d:/CodegradeAi/backend/app/api/tests/student_routes.py), [test_service.py](file:///d:/CodegradeAi/backend/app/services/test_service.py)); `RESULTS_RELEASED` wired in Phase 6 |

### Domain 10: Database Seeding & CI/CD Pipeline
| ID | Feature | Spec Ref | Role(s) | Phase | Status | Code / Endpoints / UI Routes / Tests |
| :--- | :--- | :---: | :--- | :---: | :---: | :--- |
| `FEAT-901` | Explicit containerized migrations (`alembic upgrade head`) | Sec 5 | System | 1–4 | `IMPLEMENTED` | [0001_phase1_core_tables.py](file:///d:/CodegradeAi/backend/alembic/versions/0001_phase1_core_tables.py), [0002_phase2_submissions.py](file:///d:/CodegradeAi/backend/alembic/versions/0002_phase2_submissions.py), [0003_phase3_problems.py](file:///d:/CodegradeAi/backend/alembic/versions/0003_phase3_problems.py), [0004_phase4_tests_and_ide.py](file:///d:/CodegradeAi/backend/alembic/versions/0004_phase4_tests_and_ide.py) |
| `FEAT-902` | Idempotent `--essentials` seed (env-var Admin + default settings; production guard against empty `ADMIN_PASSWORD`) | Sec 5 | System | 1 | `IMPLEMENTED` | [seed.py](file:///d:/CodegradeAi/backend/app/cli/seed.py), [test_seed.py](file:///d:/CodegradeAi/backend/tests/test_seed.py) |
| `FEAT-903` | Full `--demo` seed (2+ Judges, 10+ Students, 10 verified problems with 2+ public & 8+ hidden tests, active test, sample submissions) | Sec 5 | System | 7 | `PLANNED` | `--demo` CLI flag stubbed in [seed.py](file:///d:/CodegradeAi/backend/app/cli/seed.py) |
| `FEAT-904` | GitHub Actions CI (lint, tests, `>=70%` coverage gate, dependency & Trivy image scan, Docker build, main-only publish) | Sec 5 | System | 9 | `PLANNED` | — |
| `FEAT-905` | Mandatory AI-powered CI step (PR AI review / build summary / missing-test suggestions) | Sec 5 | System | 9 | `PLANNED` | — |

### Domain 11: Mandatory Testing, Simulation & Course Reports
| ID | Feature | Spec Ref | Role(s) | Phase | Status | Code / Endpoints / UI Routes / Tests |
| :--- | :--- | :---: | :--- | :---: | :---: | :--- |
| `FEAT-1001` | Unit & API/RBAC integration suites (`>=70%` backend coverage) | Sec 6 | QA | 1–8 | `PARTIAL` | 44 backend tests (`86%+` coverage, 0 collection warnings) + 9 runner unit tests passing for Phases 0–4; remaining suites in Phases 5–8 |
| `FEAT-1002` | Automated Hidden Test Case Sentinel Leak Crawler | Sec 6 | QA | 8 | `PLANNED` | — |
| `FEAT-1003` | Execution Engine Verdict Matrix (every language $\times$ all verdicts) | Sec 6 | QA | 2, 8 | `PLANNED` | — |
| `FEAT-1004` | Malicious Submission Containment Suite (fork bomb, RAM bomb, infinite loop, output flood, host/env/test hunt, network, disk fill) | Sec 6 | QA | 2, 8 | `PLANNED` | — |
| `FEAT-1005` | Mocked LLM & Prompt-Injection Tests (zero live API calls in tests) | Sec 6 | QA | 5, 8 | `PLANNED` | — |
| `FEAT-1006` | Playwright End-to-End Multi-Role Browser Suite | Sec 6 | QA | 8 | `PLANNED` | — |
| `FEAT-1007` | OWASP ZAP Baseline Scan + Automated Security Tests (SQLi, XSS, CSRF, rate limit) | Sec 6 | QA | 9 | `PLANNED` | — |
| `FEAT-1008` | Configurable Virtual-User Simulation (`N=50`, `<10s` median verdict, correctness & Mailpit assertions, resource report) | Sec 4, 6 | QA | 8 | `PLANNED` | — |
| `FEAT-1009` | Living Course Deliverables (`TEST_CASE_DOCUMENT.md`, `AI_USAGE_LOG.md`, `RESPONSIBLE_AI_AND_SECURITY_REPORT.md`, `DECISIONS.md`) | Sec 6–9 | Team | All | `PARTIAL` | Initialized & synced through Phase 3 + pre-Phase-4 hardening (`ADR-001`–`ADR-026`, 6 real AI case studies); 2-tool comparison, prompt evolution, fairness experiments & ZAP attachments in Phases 5–10 |
