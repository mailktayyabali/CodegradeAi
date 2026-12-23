# System Architecture, Database Schema & Sandbox Threat Model

This document specifies the container architecture, database entity design, Docker socket isolation strategy (required by **Section 3.4**), and sandbox threat model (required by **Section 8**).

---

## 1. Container & Network Topology

To satisfy the strict security rule that **the web application must not have access to the Docker socket**, the platform separates public/API traffic from container execution across isolated Docker networks.

```mermaid
flowchart TB
    subgraph PublicNet["frontend_net (Exposed Ports)"]
        Frontend["frontend (Next.js 15 UI + /api proxy)\nNon-root nextjs | Port 3000"]
        Backend["backend (FastAPI REST API)\nNon-root appuser | Port 8000"]
        Mail["mailpit (Dev SMTP & UI)\nSMTP 1025 | UI 8025"]
    end

    subgraph DataNet["backend_net (Internal Only)"]
        DB[("postgres:16-alpine\nNamed Volume pgdata")]
        Redis[("redis:7-alpine\nNamed Volume redisdata")]
        Worker["worker (Execution, AI & Email Jobs)\nNon-root appuser | Outbound HTTPS for LLM"]
    end

    subgraph SandboxControlNet["runner_net (Internal Only — Isolated)"]
        Runner["runner (Minimal Sandbox Spawner)\nNon-root runneruser | Port 8001"]
        Proxy["docker-socket-proxy (Restricted API)\nCONTAINERS=1, IMAGES=1, POST=1\nBLOCKS volumes, networks, exec, privileged"]
    end

    Frontend --> Backend
    Backend --> DB
    Backend --> Redis
    Worker --> DB
    Worker --> Redis
    Worker --> Mail
    Worker --> Runner
    Runner --> Proxy
```

### 1.1 Risk Documentation & Mitigation for Container Control (Section 3.4 Mandate)
- **The Risk:** Any process with unrestricted write access to `/var/run/docker.sock` effectively holds `root` privileges on the host machine (for example, by mounting `/` into a privileged container). If the Web Application mounted the Docker socket and suffered an RCE or SSRF vulnerability, an attacker could compromise the host and steal all hidden test cases and database secrets.
- **How We Reduce the Risk:**
  1. **Zero Socket Access in `frontend`, `backend`, and `worker`:** None of the web/API or worker containers mount `/var/run/docker.sock`.
  2. **Minimal Dedicated `runner` Service:** Only the tiny, single-purpose `runner` service sits on `runner_net`. It exposes a single internal schema-validated `/execute` endpoint receiving `{ language, source_code, stdin_cases[], limits }`—it has **no database credentials, no LLM API keys, no application secrets, and no stored hidden expected outputs**.
  3. **Socket Proxy / Restricted Daemon Capabilities:** Putting `tecnativa/docker-socket-proxy` on internal `runner_net` between `runner` and the Docker Engine blocks `VOLUMES`, `PRIVILEGED`, `NETWORKS`, `EXEC`, `SERVICES`, `SWARM`, `NODES`, and `TASKS` at the API level.
  4. **Stdin-Only Execution:** Test inputs are piped over `stdin` into the ephemeral container; expected outputs never leave `worker` memory, so even inside `runner` or the ephemeral container there are **zero expected output files** to discover.

---

## 2. Ephemeral Sandbox Specification

Every student `Run` or `Submit` spawns a disposable container from a prebuilt language image (`codegrade-lang-python`, `codegrade-lang-cpp`, `codegrade-lang-java`, `codegrade-lang-node`) with the following mandatory constraints:

| Security / Resource Control | Enforcement Flag / Mechanism | Threat Stopped |
| :--- | :--- | :--- |
| **Network Isolation** | `--network=none` | Data exfiltration, reverse shells, downloading payloads, probing internal DB/Redis services |
| **Unprivileged User** | `--user=10001:10001` | Root exploits inside container runtime |
| **Read-Only Root FS** | `--read-only` + `--tmpfs /workspace:rw,nosuid,nodev,size=32m` | Modifying system binaries, persistent malware, disk-exhaustion bombs |
| **Dropped Capabilities** | `--cap-drop=ALL` & `--security-opt=no-new-privileges:true` | `ptrace`, raw sockets, `mount`, `setuid` privilege escalation |
| **Process / Fork Limit** | `--pids-limit=64` (e.g., 16 for Python/C++, 64 for JVM/Node) | Fork bombs (`:(){ :|:& };:`, `os.fork()`) starving host PID table |
| **Memory & Swap Cap** | `--memory=<limit>m --memory-swap=<limit>m --oom-kill-disable=false` | Memory bombs (`malloc` / huge arrays) & swap thrashing -> clean `MLE` verdict |
| **CPU & Wall Time Cap** | `--cpus=1.0` + `ulimit -t` + host monotonic wall-clock watchdog | Infinite loops (`while(1){}`) & sleep hangs -> clean `TLE` verdict |
| **Output Stream Cap** | Stream reader truncates & kills process at `MAX_OUTPUT_BYTES` (e.g., `2 MB`) | `while(1) printf("A");` stdout floods crashing worker RAM/DB -> clean `OLE` verdict |
| **Compile Timeout** | Dedicated `10s` compile deadline (e.g., C++ template bombs / `#include </dev/random>`) | Compiler DoS attacks -> clean `CE` verdict |
| **Guaranteed Cleanup** | `try ... finally` forcible `kill` + `remove(force=True)` + periodic orphan reaper | Zombie containers leaking host resources |

---

## 3. Core Database Schema (PostgreSQL)

```mermaid
erDiagram
    USERS ||--o{ SESSIONS : holds
    USERS ||--o{ AUTH_TOKENS : verifies
    USERS ||--o{ SUBMISSIONS : submits
    USERS ||--o{ CODE_DRAFTS : autosaves
    USERS ||--o{ AUDIT_LOGS : triggers
    USERS ||--o{ TEST_ENROLLMENTS : joins

    PROBLEMS ||--|{ TEST_CASES : contains
    PROBLEMS ||--|{ PROBLEM_STARTER_CODES : provides
    PROBLEMS ||--o| REFERENCE_SOLUTIONS : verified_by
    PROBLEMS ||--o{ TEST_PROBLEMS : included_in

    TESTS ||--|{ TEST_PROBLEMS : schedules
    TESTS ||--o{ TEST_ENROLLMENTS : enrolls
    TESTS ||--o{ SUBMISSIONS : scopes
    TESTS ||--o{ INTEGRITY_EVENTS : monitors

    SUBMISSIONS ||--|{ SUBMISSION_CASE_RESULTS : records
    SUBMISSIONS ||--o| AI_EVALUATIONS : assessed_by
```

### 3.1 Key Tables Overview
*(Tables marked `Implemented` exist in Alembic migrations `0001_phase1_core` and `0002_phase2_submissions`; remaining tables arrive in Phases 3–6.)*

1. **`users`** *(Implemented)*: `id (GUID/UUID)`, `email (UNIQUE)`, `password_hash`, `full_name`, `role (ADMIN|TEACHER|STUDENT)`, `is_active`, `email_verified_at`, `failed_login_count`, `locked_until`, `created_at`, `updated_at`.
2. **`sessions`** *(Implemented)*: `id (GUID/UUID)`, `user_id`, `token_hash (UNIQUE)`, `csrf_token`, `ip_address`, `user_agent`, `expires_at`, `revoked_at`, `created_at`.
3. **`auth_tokens`** *(Implemented)*: `id (GUID/UUID)`, `user_id`, `token_type (EMAIL_VERIFY|PASSWORD_RESET|ACCOUNT_INVITE)`, `token_hash (UNIQUE)`, `expires_at`, `used_at`, `created_at`.
4. **`platform_settings`** *(Implemented — Singleton `id=1`)*: `enabled_languages (JSON)`, `max_time_limit_ms`, `max_memory_limit_mb`, `max_runs_per_minute`, `ai_enabled (BOOL)`, `smtp_host`, `smtp_port`, `smtp_from_email`, `smtp_from_name`, `smtp_use_tls`, `updated_at`, `updated_by_id`.
5. **`audit_logs`** *(Implemented)*: `id (GUID/UUID)`, `actor_id`, `actor_email`, `actor_role`, `action`, `target_type`, `target_id`, `metadata_json`, `ip_address`, `created_at`.
6. **`email_logs`** *(Implemented)*: `id (GUID/UUID)`, `recipient_email`, `template_type`, `subject`, `body_html`, `body_text`, `status (QUEUED|SENT|FAILED)`, `attempt_count`, `max_attempts`, `last_error`, `next_retry_at`, `created_at`, `sent_at`.
7. **`problems`** *(Phase 3)*: `id`, `author_id`, `title`, `slug`, `statement_md`, `input_format_md`, `output_format_md`, `constraints_md`, `difficulty`, `tags[]`, `time_limit_ms`, `memory_limit_mb`, `total_marks`, `comparison_mode`, `float_tolerance`, `count_public_in_score`, `stop_on_first_fail`, `ai_weight_percent`, `judge_marking_notes`, `status (DRAFT|PUBLISHED|ARCHIVED)`, `reference_verified_at`.
8. **`problem_starter_codes`** *(Phase 3)*: `id`, `problem_id`, `language`, `code`.
9. **`reference_solutions`** *(Phase 3)*: `id`, `problem_id`, `language`, `source_code`, `last_verified_status`, `verification_report_json`.
10. **`test_cases`** *(Phase 3 — Strict Server-Side Access Rule)*: `id`, `problem_id`, `ordinal`, `is_public (BOOL)`, `weight`, `input_text`, `expected_output_text`, `explanation`.
11. **`tests`** *(Phase 4)*: `id`, `creator_id`, `title`, `description`, `opens_at`, `closes_at`, `duration_minutes`, `allowed_languages[]`, `max_submissions_per_problem`, `scoring_mode (PARTIAL|ALL_OR_NOTHING)`, `aggregation_mode (BEST|LAST)`, `wrong_attempt_penalty`, `access_code (UNIQUE)`, `access_password_hash`, `results_released_at`, `show_leaderboard`, `show_ai_feedback`.
12. **`test_problems`** *(Phase 4)*: `test_id`, `problem_id`, `display_order`, `marks_override`.
13. **`test_enrollments`** *(Phase 4)*: `id`, `test_id`, `student_id`, `started_at`, `expires_at` *(server clock)*, `submitted_at`, `auto_submitted (BOOL)`.
14. **`code_drafts`** *(Phase 4)*: `id`, `student_id`, `test_id`, `problem_id`, `language`, `source_code`, `updated_at`.
15. **`submissions`** *(Implemented Phase 2; scoring/override/AI columns added in Phases 5–6)*: `id`, `student_id`, `test_id` *(nullable until Phase 4 FK)*, `problem_id` *(nullable until Phase 3 FK)*, `language`, `source_code`, `status (QUEUED|RUNNING|FINISHED)`, `verdict (AC|WA|CE|RE|TLE|MLE|OLE|IE)`, `passed_count`, `total_count`, `peak_time_ms`, `peak_memory_kb`, `compile_output`, `comparison_mode`, `float_tolerance`, `stop_on_first_fail`, `time_limit_ms`, `memory_limit_mb`, `retry_count`, `max_retries`, `last_error`, `next_retry_at`, `started_at`, `created_at`, `judged_at`.
16. **`submission_case_results`** *(Implemented Phase 2)*: `id`, `submission_id`, `test_case_id` *(nullable until Phase 3 FK)*, `ordinal`, `is_public`, `verdict`, `time_ms`, `memory_kb`, `actual_output`, `stderr` *(stored for Teacher review; **never** serialized to Student if `is_public == false`; hidden `stderr` redacted via `redact_stderr_for_student`)*.
17. **`ai_evaluations`** *(Phase 5)*: `id`, `submission_id`, `status (COMPLETED|UNAVAILABLE|SKIPPED)`, `model_name`, `prompt_version`, `assessment`, `score`, `confidence`, `reasoning`, `detected_issues_json`, `time_complexity`, `space_complexity`, `quality_notes`, `raw_response`, `created_at`.
18. **`integrity_events`** *(Phase 4)*: `id`, `test_id`, `student_id`, `problem_id`, `event_type (TAB_HIDDEN|WINDOW_BLUR|PASTE|FULLSCREEN_EXIT)`, `metadata_json`, `occurred_at`.

---

## 4. Zero-Leak Architectural Guardrails for Hidden Test Cases

To guarantee the automated **Hidden Test Case Leak Test (Section 6)** passes unconditionally:
1. **Separate SQL Projections / DTOs:** Student controllers query a restricted repository method `getPublicTestCases(problemId)` (`WHERE is_public = TRUE`). Student DTO schemas lack `input_text`, `expected_output_text`, and `actual_output` fields on hidden case results by static type definition.
2. **Sanitized Runtime Error Messages:** When a hidden test case causes a `RE` (e.g., `ValueError: invalid literal for int() with base 10: 'SECRET_INPUT'`), raw `stderr` from hidden test runs is **redacted** to the exception class/exit signal only for students (full `stderr` remains visible to Teachers).
3. **LLM Redaction Gate:** The AI Judge payload builder receives only `(problem_metadata, source_code, overall_verdict, passed_count, total_count, public_case_verdicts)`—it has no database reference to hidden `test_cases` rows.
