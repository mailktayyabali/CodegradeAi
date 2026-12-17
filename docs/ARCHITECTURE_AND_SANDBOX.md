# System Architecture, Database Schema & Sandbox Threat Model

This document specifies the container architecture, database entity design, Docker socket isolation strategy (required by **Section 3.4**), and sandbox threat model (required by **Section 8**).

---

## 1. Container & Network Topology

To satisfy the strict security rule that **the web application must not have access to the Docker socket**, the platform separates public/API traffic from container execution across isolated Docker networks.

```mermaid
flowchart TB
    subgraph PublicNet["frontend_net (Exposed Ports)"]
        Web["web (Web UI + REST/WS API)\nNon-root user | Port 3000/8000"]
        Mail["mailpit (Dev SMTP & UI)\nSMTP 1025 | UI 8025"]
    end

    subgraph DataNet["backend_net (Internal Only)"]
        DB[("postgres:16\nNamed Volume pgdata")]
        Redis[("redis:7\nJob Queue & Pub/Sub")]
        Worker["worker (Execution, AI & Email Jobs)\nNon-root user | Outbound HTTPS for LLM"]
    end

    subgraph SandboxControlNet["runner_net (Internal Only — Isolated)"]
        Runner["runner (Minimal Sandbox Spawner)\nInternal RPC/HTTP only"]
        Proxy["docker-socket-proxy ( Restricted API )\nPOST containers/create, start, wait, kill, stop\nBLOCKS volumes, host mounts, privileged, network"]
    end

    Web --> DB
    Web --> Redis
    Web --> Mail
    Worker --> DB
    Worker --> Redis
    Worker --> Mail
    Worker --> Runner
    Runner --> Proxy
```

### 1.1 Risk Documentation & Mitigation for Container Control (Section 3.4 Mandate)
- **The Risk:** Any process with unrestricted write access to `/var/run/docker.sock` effectively holds `root` privileges on the host machine (for example, by mounting `/` into a privileged container). If the Web Application mounted the Docker socket and suffered an RCE or SSRF vulnerability, an attacker could compromise the host and steal all hidden test cases and database secrets.
- **How We Reduce the Risk:**
  1. **Zero Socket Access in `web` and `worker`:** Neither the `web` container nor the `worker` container mounts `/var/run/docker.sock`.
  2. **Minimal Dedicated `runner` Service:** Only the tiny, single-purpose `runner` service sits on `runner_net`. It exposes a single internal schema-validated `/execute` endpoint receiving `{ language, source_code, stdin_cases[], limits }`—it has **no database credentials, no LLM API keys, no application secrets, and no stored hidden expected outputs**.
  3. **Socket Proxy / Restricted Daemon Capabilities:** Putting a read/filter layer (`tecnativa/docker-socket-proxy` or rootless Docker / gVisor `runsc` where supported) between `runner` and the Docker Engine blocks `VOLUMES`, `PRIVILEGED`, `NETWORKS`, `EXEC`, and host bind-mounts at the API level.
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
1. **`users`**: `id (UUID)`, `email (UNIQUE)`, `password_hash`, `full_name`, `role (ADMIN|TEACHER|STUDENT)`, `is_active`, `email_verified_at`, `failed_login_count`, `locked_until`, `created_at`.
2. **`platform_settings`** *(Singleton/Key-Value)*: `enabled_languages[]`, `max_time_limit_ms`, `max_memory_limit_mb`, `ai_enabled (BOOL)`, `max_runs_per_minute`, `smtp_config_overrides`.
3. **`problems`**: `id`, `author_id`, `title`, `slug`, `statement_md`, `input_format_md`, `output_format_md`, `constraints_md`, `difficulty`, `tags[]`, `time_limit_ms`, `memory_limit_mb`, `total_marks`, `comparison_mode`, `float_tolerance`, `count_public_in_score`, `stop_on_first_fail`, `ai_weight_percent`, `judge_marking_notes`, `status (DRAFT|PUBLISHED|ARCHIVED)`, `reference_verified_at`.
4. **`problem_starter_codes`**: `id`, `problem_id`, `language`, `code`.
5. **`reference_solutions`**: `id`, `problem_id`, `language`, `source_code`, `last_verified_status`, `verification_report_json`.
6. **`test_cases`** *(Strict Server-Side Access Rule)*: `id`, `problem_id`, `ordinal`, `is_public (BOOL)`, `weight`, `input_text`, `expected_output_text`, `explanation`.
7. **`tests`**: `id`, `creator_id`, `title`, `description`, `opens_at`, `closes_at`, `duration_minutes`, `allowed_languages[]`, `max_submissions_per_problem`, `scoring_mode (PARTIAL|ALL_OR_NOTHING)`, `aggregation_mode (BEST|LAST)`, `wrong_attempt_penalty`, `access_code (UNIQUE)`, `access_password_hash`, `results_released_at`, `show_leaderboard`, `show_ai_feedback`.
8. **`test_problems`**: `test_id`, `problem_id`, `display_order`, `marks_override`.
9. **`test_enrollments`**: `id`, `test_id`, `student_id`, `started_at`, `expires_at` *(server clock)*, `submitted_at`, `auto_submitted (BOOL)`.
10. **`code_drafts`**: `id`, `student_id`, `test_id`, `problem_id`, `language`, `source_code`, `updated_at`.
11. **`submissions`**: `id`, `student_id`, `test_id`, `problem_id`, `language`, `source_code`, `status (QUEUED|RUNNING|FINISHED)`, `verdict (AC|WA|CE|RE|TLE|MLE|OLE|IE)`, `passed_count`, `total_count`, `peak_time_ms`, `peak_memory_kb`, `compile_output`, `exec_score`, `ai_score`, `combined_score`, `override_score`, `teacher_feedback`, `flagged_for_review (BOOL)`, `flag_reasons[]`, `retry_count`, `created_at`, `judged_at`.
12. **`submission_case_results`**: `id`, `submission_id`, `test_case_id`, `is_public`, `verdict`, `time_ms`, `memory_kb`, `actual_output` *(stored for Teacher review; **never** serialized to Student if `is_public == false`)*.
13. **`ai_evaluations`**: `id`, `submission_id`, `status (COMPLETED|UNAVAILABLE|SKIPPED)`, `model_name`, `prompt_version`, `assessment`, `score`, `confidence`, `reasoning`, `detected_issues_json`, `time_complexity`, `space_complexity`, `quality_notes`, `raw_response`, `created_at`.
14. **`integrity_events`**: `id`, `test_id`, `student_id`, `problem_id`, `event_type (TAB_HIDDEN|WINDOW_BLUR|PASTE|FULLSCREEN_EXIT)`, `metadata_json`, `occurred_at`.
15. **`audit_logs`**: `id`, `actor_id`, `action`, `target_type`, `target_id`, `metadata_json`, `ip_address`, `created_at`.
16. **`email_logs`**: `id`, `recipient_email`, `template_type`, `subject`, `status (QUEUED|SENT|FAILED)`, `attempt_count`, `last_error`, `sent_at`.

---

## 4. Zero-Leak Architectural Guardrails for Hidden Test Cases

To guarantee the automated **Hidden Test Case Leak Test (Section 6)** passes unconditionally:
1. **Separate SQL Projections / DTOs:** Student controllers query a restricted repository method `getPublicTestCases(problemId)` (`WHERE is_public = TRUE`). Student DTO schemas lack `input_text`, `expected_output_text`, and `actual_output` fields on hidden case results by static type definition.
2. **Sanitized Runtime Error Messages:** When a hidden test case causes a `RE` (e.g., `ValueError: invalid literal for int() with base 10: 'SECRET_INPUT'`), raw `stderr` from hidden test runs is **redacted** to the exception class/exit signal only for students (full `stderr` remains visible to Teachers).
3. **LLM Redaction Gate:** The AI Judge payload builder receives only `(problem_metadata, source_code, overall_verdict, passed_count, total_count, public_case_verdicts)`—it has no database reference to hidden `test_cases` rows.
