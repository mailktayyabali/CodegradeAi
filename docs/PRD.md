# Product Requirements Document (PRD)
## CodeGrade AI — Containerized Online Code Judge & AI Assessment Platform

- **Document Status:** Baseline v1.1 (Synced post Phase 0–1)
- **Course:** AI-Driven Software Development (PBL Project)
- **Team Size:** 2 Engineers
- **Locked Stack:** FastAPI + PostgreSQL 16 + Redis 7 + Next.js 15 (App Router, TypeScript, Tailwind CSS v4) + Mailpit
- **Deployment Target:** Self-hosted single-command Docker Compose (`docker compose up`)
- **Related Trackers:** [Extracted Features Matrix](file:///d:/CodegradeAi/docs/FEATURES.md) | [AI Decision Log](file:///d:/CodegradeAi/docs/DECISIONS.md)

---

## 1. Executive Summary & Product Vision

**CodeGrade AI** is a self-hosted, containerized web platform for programming education and timed coding assessments. Teachers author reusable coding problems with public examples and strictly isolated server-side hidden test cases. Students solve problems in a browser-based split-pane IDE, run code against public/custom inputs, and submit solutions for automated grading.

Grading combines two independent evaluators under human oversight:
1. **Sandboxed Execution Engine (Deterministic Judge):** Compiles and executes untrusted student code inside disposable, network-isolated Linux containers against public and hidden test cases via `stdin`/`stdout`.
2. **AI Second Judge (Semantic & Honesty Judge):** Analyzes code correctness, algorithmic complexity, readability, constraint adherence, and academic honesty (e.g., catching hardcoded outputs that cheat weak test suites) without ever seeing hidden test data or student PII.

The **Teacher/Judge always retains final authority**—disagreements between the execution engine and AI judge are automatically flagged for review, scores can be overridden, and results remain hidden until explicitly released.

---

## 2. Goals & Non-Goals

### 2.1 Product Goals
- **Zero-Friction Reproducibility:** Start the entire stack (Web/API, PostgreSQL, Queue/Workers, Isolated Sandbox Runner, Mail Catcher) with `docker compose up` requiring nothing on the host except Docker.
- **Zero Hidden-Data Leakage:** Guarantee mathematically and architecturally that hidden test inputs and expected outputs never appear in any student API response, page source, JS bundle, error message, execution container filesystem, or outbound LLM payload.
- **Defense-in-Depth Execution:** Contain infinite loops, fork bombs, memory bombs, output floods, filesystem snooping, and network attempts without crashing the host, web server, or sibling student submissions.
- **Resilient Hybrid Grading:** Deliver deterministic verdicts even when the external LLM provider is slow, rate-limited, or offline, falling back cleanly and flagging submissions for manual teacher review.
- **Classroom-Scale Performance:** Sustain **50 concurrent students** running and submitting code simultaneously with a responsive UI and a **median submit-to-verdict time under 10 seconds**.

### 2.2 Explicit Non-Goals
- Sending student code to third-party/paid online compiler APIs (all execution is strictly self-hosted).
- Multi-file or GUI/web-server student submissions (all problems follow the standard competitive/academic `stdin` $\rightarrow$ `stdout` contract).
- Fully autonomous grading without human override capability.

---

## 3. User Personas & Access Matrix

> [!IMPORTANT]
> All role permissions **must be enforced server-side** on every API route and database query—never solely by hiding frontend controls.

### 3.1 Personas
1. **Platform Administrator (`ADMIN`)** — Provisions staff/student accounts, configures language/resource caps and AI/SMTP settings, monitors worker queues and runner health, and audits sensitive platform actions.
2. **Teacher / Judge (`TEACHER`)** — Authors verified coding problems, schedules timed tests, monitors live student drafts and integrity signals, reviews flagged AI/execution disagreements, overrides marks, and controls result publication.
3. **Student (`STUDENT`)** — Enrolls in tests, writes and tests solutions in a split-pane browser IDE under a server-enforced timer, tracks live submission verdicts, and reviews released scores and feedback.

### 3.2 Role Permission Matrix

| Capability | Admin | Teacher / Judge | Student |
| :--- | :---: | :---: | :---: |
| Separate dedicated login portal (`/admin/login`) | Yes | No | No |
| Standard user login (`/login`), password reset, email verification | — | Yes | Yes |
| Create / edit / deactivate / delete Teachers & Students | Yes | No | No |
| Bulk import Students via CSV | Yes | No | No |
| Configure enabled languages, max CPU/RAM caps, AI kill-switch, SMTP | Yes | No | No |
| Monitor queue depth, running/failed jobs, worker & runner health | Yes | No | No |
| View platform-wide Audit Log | Yes | No | No |
| Create / edit / publish / archive problems & hidden test cases | Read-all | Yes | No |
| Use AI Test Case Assistant & verify reference solutions | No | Yes | No |
| Create timed tests, set access codes/passwords, assign students | Read-all | Yes | No |
| View all student submissions, hidden per-test outputs & AI breakdown | Read-all | Yes | No |
| View unsubmitted live student code drafts & integrity events | Read-all | Yes | No |
| Rejudge submission/problem, override marks, release results, export CSV | No | Yes | No |
| Self-register or accept email invitation | No | Invite only | Yes |
| Join test via access code (+ optional test password) | No | No | Yes |
| Run code on public/custom cases & Submit against all cases | No | Preview | Yes |
| View own submission history & released scores/feedback | No | No | Yes |

---

## 4. Detailed Functional Requirements

### FR-100: Authentication & Account Lifecycle
- **FR-101 (Password Security):** Hash all passwords using Argon2id (`argon2-cffi`). Never store or log plaintext passwords.
- **FR-102 (Dual Login Portals):** Provide a dedicated Admin login page (`/admin/login` $\rightarrow$ `POST /api/auth/admin/login`) distinct from the Teacher/Student login page (`/login` $\rightarrow$ `POST /api/auth/login`) with strict server-side cross-portal rejection.
- **FR-103 (Email Verification, Invites & Password Reset):** Send time-limited, single-use SHA-256-hashed tokens via email for account verification (`EMAIL_VERIFY`), invited onboarding (`/accept-invite`), and forgot/reset password (`PASSWORD_RESET`, revoking all active sessions on completion).
- **FR-104 (Session Security & Brute-Force Lockout):** Use HTTP-only, `SameSite=lax` session cookies (`cg_session` backed by server `sessions` table) paired with per-session `X-CSRF-Token` header verification on mutations. Enforce IP rate limiting and temporary account lockout (`423 Locked` for `LOCKOUT_MINUTES` after `MAX_LOGIN_ATTEMPTS` consecutive failures), logged to `audit_logs`.
- **FR-105 (Bulk CSV Student Onboarding):** Admin can upload a CSV (`email,full_name[,password]`) to create/invite student accounts in bulk, receiving a row-by-row `CREATED`/`SKIPPED`/`ERROR` summary while welcome/invitation emails dispatch asynchronously.

### FR-200: Problem Bank, Test Cases & Reference Verification
- **FR-201 (Problem Schema):** Every problem stores: `title`, `statement` (Markdown), `input_format`, `output_format`, `constraints`, `difficulty` (`Easy` | `Medium` | `Hard`), `tags[]`, `time_limit_ms` (capped by Admin max), `memory_limit_mb` (capped by Admin max), `total_marks`, `comparison_mode`, `count_public_in_score` (boolean), `stop_on_first_fail` (boolean), `ai_weight_percent` ($0\text{–}100$), `judge_marking_notes` (for AI Judge), `starter_code` per language, and `status` (`DRAFT` | `PUBLISHED` | `ARCHIVED`).
- **FR-202 (Public vs Hidden Test Cases):**
  - **Public Test Cases ($\ge 2$ required per problem):** Shown in the Student Solve View with full `input` and `expected_output`.
  - **Hidden Test Cases ($\ge 8$ required per problem, including edge cases & max-constraint inputs):** Stored strictly on the server; excluded at the query/DTO layer from every student-reachable endpoint.
  - Each test case carries a numeric `weight` (points) and ordering index.
- **FR-203 (Output Comparison Modes):** Configurable per problem:
  1. `IGNORE_TRAILING_WHITESPACE` *(Default)* — Trims trailing spaces per line and trailing blank lines.
  2. `EXACT` — Byte-for-byte match.
  3. `TOKEN` — Whitespace-delimited token sequence match.
  4. `FLOAT_TOLERANCE` — Numeric token comparison within configurable absolute/relative $\epsilon$ (e.g., $10^{-6}$).
- **FR-204 (Single & Bulk Test Case Upload):** Teachers can add/edit test cases individually or upload in bulk via `.zip` (paired `in/*.txt` and `out/*.txt`), `.json`, or `.csv`.
- **FR-205 (Mandatory Pre-Publish Reference Gate):** A problem **cannot** transition to `PUBLISHED` until the teacher uploads a reference solution and the execution engine confirms it passes **100% of public and hidden test cases** within the problem's time and memory limits.
- **FR-206 (Reusable Question Bank):** Published problems live in a central bank and can be attached to multiple tests without duplicating hidden test data cleanly or via versioned snapshots.

### FR-300: Timed Tests & Student Solve View
- **FR-301 (Test Configuration):** Teacher configures title, description, selected problems, `opens_at`, `closes_at`, `duration_minutes`, `allowed_languages[]`, `max_submissions_per_problem`, `scoring_mode` (`PARTIAL` | `ALL_OR_NOTHING`), `aggregation_mode` (`BEST` | `LAST`), `wrong_attempt_penalty`, `access_code`, optional `access_password`, `show_leaderboard` (boolean), `show_ai_feedback` (boolean), and assigned student roster (or open join via access code).
- **FR-302 (Split-Pane Solve IDE):**
  - **Left Pane:** Problem list with live per-problem status (`NOT_ATTEMPTED`, `ATTEMPTED`, `SOLVED`), server-synchronized countdown timer, rendered Markdown statement, constraints, and copyable public examples.
  - **Right Pane:** Monaco (or CodeMirror 6) editor with syntax highlighting, language selector (restricted to test's allowed languages & Admin's enabled languages) pre-loading starter code or restored draft, Run/Submit toolbar, and console output drawer.
- **FR-303 (Run Workflow — Public & Custom Input):** Executes code against public test cases and/or an optional student-supplied custom `stdin` box. Returns per-case `input`, `expected_output`, `actual_output`, `verdict`, `time_ms`, `memory_kb`, and compiler/runtime `stderr`. Does not count toward submission limit; rate-limited per minute.
- **FR-304 (Submit Workflow — Full Judging):** Queues submission against **all** public and hidden test cases.
  - Live status progression (`QUEUED` $\rightarrow$ `RUNNING` $\rightarrow$ `FINISHED`) via WebSockets, SSE, or short-interval polling.
  - Displays overall verdict, passed count (e.g., `14 / 20 passed`), peak time & memory, and safe compile/runtime diagnostic type.
  - **Strict Privacy Rule:** For any hidden test case, students see *only* its case number and verdict (`AC`, `WA`, `TLE`, etc.)—never `input`, `expected_output`, `actual_output`, or raw stack traces containing input data.
- **FR-305 (Autosave & Server-Expiry Auto-Submit):** Editor autosaves drafts per `(test_id, problem_id, language)` to the server (also visible to teachers live). When a student's server-authoritative timer expires, unsubmitted active drafts are automatically submitted once.
- **FR-306 (Submission Rate & Concurrency Controls):** Enforce configurable max runs/minute, max total submissions per `(student, test, problem)`, and a strict mutex allowing **at most 1 in-progress submission** per `(student, problem)`.

### FR-400: Self-Hosted Sandboxed Code Execution Engine
- **FR-401 (Supported Languages):** Minimum 3 languages from `{C, C++, Java, JavaScript, Python}`, mandating **Python** plus **at least one compiled language** (recommended default set: **Python 3.12, C++20 [g++], Java 21, JavaScript [Node 20]**).
- **FR-402 (Verdict Taxonomy):**
  - `AC` — Accepted
  - `WA` — Wrong Answer
  - `CE` — Compilation Error
  - `RE` — Runtime Error (non-zero exit / signal other than timeout/OOM)
  - `TLE` — Time Limit Exceeded (wall-clock or CPU time)
  - `MLE` — Memory Limit Exceeded (cgroup OOM kill / peak RSS cap)
  - `OLE` — Output Limit Exceeded (`stdout`/`stderr` exceeds byte cap)
  - `IE` — Internal Error (platform/runner failure; automatically retried and **never** penalized or blamed on the student)
- **FR-403 (Ephemeral Container Sandbox Controls):**
  - Fresh container created per run and forcibly killed + removed (`docker rm -f`) immediately afterward.
  - `--network none` (complete network disablement).
  - Non-root user inside container (`UID >= 10000`).
  - Read-only root filesystem (`--read-only`) with bounded temporary scratch space (`tmpfs`).
  - Enforced cgroup limits: CPU cores/time, RAM (`--memory` = `--memory-swap`), PIDs (`--pids-limit` against fork bombs), file size (`ulimit -f`), compile timeout, and output stream truncation cap.
  - `--cap-drop=ALL` and `--security-opt=no-new-privileges:true`.
  - **Zero test files inside container:** Input streams over `stdin` pipe; output comparison runs in the worker process outside the container.
  - **Docker Socket Isolation:** The Web App container **must not** mount `/var/run/docker.sock`. Container spawning is isolated to a dedicated internal Runner service (documented threat model in `docs/ARCHITECTURE_AND_SANDBOX.md`).
- **FR-404 (Queue Resilience):** Configurable worker concurrency, persistent job state across restarts, stuck-job recovery reaper, automatic retries on `IE`, and non-blocking graceful backpressure under heavy load.

### FR-500: Scoring, Moderation & Analytics
- **FR-501 (Hybrid Score Formula):**
  - Execution Score $S_{\text{exec}} \in [0, 100]$: either `PARTIAL` ($\frac{\sum \text{passed weights}}{\sum \text{applicable weights}} \times 100$) or `ALL_OR_NOTHING` ($100$ iff all cases pass, else $0$).
  - AI Score $S_{\text{ai}} \in [0, 100]$: returned by validated AI Judge response.
  - Combined Score before penalty/override (with problem weight $w_{\text{ai}} \in [0, 1]$, $w_{\text{exec}} = 1 - w_{\text{ai}}$):
    $$S_{\text{combined}} = \text{Marks} \times \frac{w_{\text{exec}} S_{\text{exec}} + w_{\text{ai}} S_{\text{ai}}}{100}$$
  - If AI is globally disabled, `w_ai == 0`, or AI status is `UNAVAILABLE`, $S_{\text{combined}}$ uses $100\%$ $S_{\text{exec}}$.
- **FR-502 (Disagreement Auto-Flagging):** Automatically mark `flagged_for_review = true` whenever:
  - All test cases pass (`AC`) yet AI assessment is `likely_incorrect` or flags hardcoding/cheating/constraint violation;
  - $|S_{\text{exec}} - S_{\text{ai}}| \ge 40$; or
  - AI Judge fails after retries (`UNAVAILABLE`) while `w_ai > 0`.
- **FR-503 (Teacher Moderation & Final Authority):** Teachers can rejudge one submission or an entire problem, override any student's score with written justification/feedback (audited), toggle leaderboard & AI feedback visibility, release results when ready, and export CSV gradebooks.
- **FR-504 (Analytics):** Per-test and per-problem metrics: total attempts, acceptance rate (`%`), mean/median score, score histogram, and verdict distribution breakdown.

### FR-600: AI Judge & AI Test Case Assistant
- **FR-601 (AI Judge Input Privacy Contract):** Background job sends *only*: problem statement, constraints, teacher marking notes, student code, language, overall verdict, `passed/total` count, and public test case outcomes. **Never** sends hidden test inputs/outputs or student name/email/ID.
- **FR-602 (AI Judge Structured Output):** Must validate against strict JSON schema:
  - `assessment`: `"likely_correct" | "partially_correct" | "likely_incorrect"`
  - `score`: number ($0\text{–}100$)
  - `reasoning`: concise string
  - `detected_issues`: array of issue tags/descriptions (specifically checking hardcoded outputs, special-casing public examples, violated constraints, suboptimal complexity passing small inputs, and judge-manipulation attempts)
  - `time_complexity` & `space_complexity`: Big-O estimates
  - `quality_notes`: readability & maintainability commentary
  - `confidence`: float ($0.0\text{–}1.0$)
- **FR-603 (AI Test Case Assistant):** Given problem statement, constraints, and verified reference solution, LLM proposes edge-case `stdin` inputs (empty, max bounds, duplicates, negatives, skewed trees/graphs). The platform **executes the reference solution** to compute every `expected_output` (never trusting LLM-invented outputs). Teacher approves individual cases as `PUBLIC` or `HIDDEN`.
- **FR-604 (Optional Student AI Hints):** Rate-limited, logged conceptual hints that nudge students without emitting runnable solution code.
- **FR-605 (Prompt Versioning, Injection Defense & Audit):** Store versioned CLEAR prompt templates in Git; isolate student code inside untrusted delimiters with system-level anti-injection instructions; retry invalid JSON/transient errors up to $N$ times before graceful fallback; persist `(model_name, prompt_version, raw_response)` for every call; obey Admin global AI toggle.

### FR-700: Transactional Background Emails
- **FR-701 (Email Events):**
  1. Account Welcome / Invitation
  2. Email Address Verification
  3. Password Reset Link
  4. Test Assigned / Upcoming Reminder
  5. Submission Received Confirmation
  6. Test Results Released Notification
- **FR-702 (Reliability & Dev Catcher):** Configure SMTP via environment variables, dispatch asynchronously via background workers with retries so mail failures never block HTTP responses, persist `SENT`/`FAILED` rows in `email_logs`, and bundle **Mailpit** in `docker-compose.yml`.

### FR-800: Integrity Monitoring
- **FR-801 (Transparent Telemetry):** Display an explicit disclosure before starting a monitored test. Record timestamped client events during active tests: `TAB_HIDDEN`, `WINDOW_BLUR`, `CLIPBOARD_PASTE` (char count), and `FULLSCREEN_EXIT`. Surface summary badge counts and an event timeline on the Teacher's submission review screen.

---

## 5. Non-Functional Requirements (NFRs)

| ID | Category | Requirement & Verification Target |
| :--- | :--- | :--- |
| **NFR-01** | **Security** | Mitigate OWASP Top 10 (parameterized SQL, sanitized Markdown/XSS, CSRF protection, server-side RBAC/IDOR checks, security headers, rate limits) + OWASP ZAP baseline scan documented & remediated. |
| **NFR-02** | **Performance** | With **50 concurrent virtual students** browsing, autosaving, running, and submitting, web endpoints remain responsive and **median submit-to-verdict latency is $< 10\text{ seconds}$** (proven via automated Section 6 simulation report). |
| **NFR-03** | **Reliability** | `/health` endpoint verifying DB, Queue, and Runner readiness; structured leveled JSON logging; friendly error pages; zero lost submissions across worker restarts. |
| **NFR-04** | **Usability** | Responsive layout optimized for standard $13\text{''–}15\text{''}$ student laptops ($1280 \times 720$ and up) with accessible contrast and keyboard-friendly editor shortcuts. |
| **NFR-05** | **Maintainability & QA** | $\ge 70\%$ automated backend line coverage enforced in CI; idempotent `--essentials` and `--demo` seeding; vulnerability-scanned multi-stage non-root Docker images. |

---

## 6. Key User Flows & State Machines

### 6.1 Submission Lifecycle State Machine
```mermaid
stateDiagram-v2
    [*] --> QUEUED: Student clicks Submit
    QUEUED --> RUNNING: Execution Worker claims job
    RUNNING --> IE_RETRY: Platform / Docker fault (Internal Error)
    IE_RETRY --> QUEUED: Bounded auto-retry
    RUNNING --> EXEC_DONE: Verdict & metrics saved (AC/WA/CE/RE/TLE/MLE/OLE)
    EXEC_DONE --> AI_QUEUED: AI enabled & w_ai >= 0
    EXEC_DONE --> FINALIZED: AI disabled by Admin
    AI_QUEUED --> FINALIZED: Validated AI JSON saved (flagged if disagreement)
    AI_QUEUED --> FINALIZED_FALLBACK: Retries exhausted -> AI UNAVAILABLE + Flagged for Review
    FINALIZED --> RELEASED: Teacher clicks Release Results (or overrides score)
    FINALIZED_FALLBACK --> RELEASED: Teacher reviews, optionally overrides & releases
```

### 6.2 Core Screen Inventory
1. **Public / Auth:** `/`, `/login`, `/admin/login`, `/register`, `/verify-email`, `/forgot-password`, `/reset-password`, `/accept-invite`, `/forbidden`
2. **Admin Portal:** `/admin/dashboard` (Queue, Worker & Runner Monitor), `/admin/users` (CRUD + CSV Import), `/admin/settings` (Languages, Limits, AI, SMTP), `/admin/overview` (All Problems/Tests/Submissions — Phase 3–4), `/admin/audit-logs`, `/admin/email-logs`
3. **Teacher Portal:** `/teacher` (Dashboard shell), `/teacher/problems` (Question Bank), `/teacher/problems/:id/edit` (Markdown, Starter Code, Public/Hidden Tests, AI Test Assistant, Reference Verification), `/teacher/tests`, `/teacher/tests/:id/manage` (Submissions, Flagged Disagreements, Live Drafts, Integrity Timeline, Rejudge, Score Override, Release & CSV Export, Analytics)
4. **Student Portal:** `/student` (Dashboard shell), `/student/tests` (Assigned + Access-Code Join), `/student/tests/:testId/solve/:problemId` (Split-Pane IDE, Timer, Run/Custom Input, Live Submit), `/student/tests/:testId/results` (Submission History, Released Scores, Teacher & AI Feedback, Optional Leaderboard)
