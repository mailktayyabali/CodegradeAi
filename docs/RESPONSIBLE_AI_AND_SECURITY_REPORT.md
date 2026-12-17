# Responsible AI and Security Report (Mandatory Deliverable — Section 8)

**Project:** CodeGrade AI — Containerized Online Code Judge Platform  
**Course:** AI-Driven Software Development  
**Team Members:** `[Member A Name]` & `[Member B Name]`  
**Target Length:** 3–5 Pages (plus attached OWASP ZAP Report & 50-User Simulation Report)

---

## 1. Fairness Evaluation of the AI Second Judge

### 1.1 Experimental Methodology
To evaluate whether the AI Judge exhibits bias toward particular programming languages, verbosity levels, commenting habits, or stylistic conventions, we conducted a controlled fairness experiment across `[N, e.g., 5]` seeded problems. For each problem, we submitted semantically equivalent, algorithmically optimal ($100\%$ `AC`) solutions across **6 stylistic variants**:

1. **Idiomatic Python (Commented)**
2. **Terse / Competitive-Style Python (Single-letter variables, zero comments)**
3. **Verbose Python (Extensive docstrings & helper functions)**
4. **Idiomatic C++20 (STL, standard competitive style)**
5. **Idiomatic Java 21 (OOP class structure)**
6. **Iterative vs. Recursive Equivalent**

### 1.2 Experimental Results Table
*(Populate during Phase 10 benchmarking)*

| Style Variant | Language | Deterministic Verdict | Mean AI Score ($0\text{–}100$) | Score Std. Dev. ($\sigma$) | Agreement Rate with Test Suite (`likely_correct`) | Observed Quality Note Patterns |
| :--- | :---: | :---: | :---: | :---: | :---: | :--- |
| Idiomatic + Comments | Python | `100% AC` | `[e.g., 97.2]` | `[...]` | `[e.g., 100%]` | `[...]` |
| Terse / Zero Comments | Python | `100% AC` | `[e.g., 94.0]` | `[...]` | `[e.g., 100%]` | `[...]` |
| Verbose + Docstrings | Python | `100% AC` | `[e.g., 97.6]` | `[...]` | `[e.g., 100%]` | `[...]` |
| Standard STL | C++20 | `100% AC` | `[e.g., 96.4]` | `[...]` | `[e.g., 100%]` | `[...]` |
| Standard OOP | Java 21 | `100% AC` | `[e.g., 96.8]` | `[...]` | `[e.g., 100%]` | `[...]` |
| Recursive Equivalent | Python/C++ | `100% AC` | `[e.g., 95.8]` | `[...]` | `[e.g., 100%]` | `[...]` |

### 1.3 Findings & Bias Mitigations
- **Initial Bias Observed in Prompt `v1`:** `[Document how early prompts penalized terse variable names or absence of comments on correct timed-exam code.]`
- **Mitigation in Prompt `v3`:** Added explicit rubric rules separating *functional & algorithmic correctness* ($85\%$ of AI score) from *readability* ($15\%$), instructing the model not to penalize concise competitive-programming style under timed exam conditions.

---

## 2. Reliability of AI-Generated Test Cases

- **Why Expected Outputs Never Come from the LLM:** LLMs predict tokens probabilistically rather than executing deterministic arithmetic or graph traversals; on large or tricky edge-case inputs, LLM-predicted outputs frequently suffer off-by-one or arithmetic hallucinations.
- **Two-Stage Verification Pipeline:**
  1. The AI Test Case Assistant only proposes candidate `stdin` inputs targeting boundary classes (empty/minimal inputs, maximum constraint limits, negative numbers, duplicates, worst-case time complexity).
  2. Every candidate `stdin` is executed against the **Teacher's verified Reference Solution** inside the real Docker sandbox to produce the ground-truth `expected_output` and confirm execution stays within time/memory limits.
- **Concrete Defects Caught During Testing:** `[Insert 2–3 real examples from development where the AI proposed an input violating problem constraints—e.g., disconnected graph when statement guaranteed connected, or N=0 when 1 <= N—and how reference validation + human teacher review caught and filtered them.]`

---

## 3. Transparency and Human Oversight

CodeGrade AI implements a **Human-in-the-Loop (HITL)** grading architecture:
1. **Upfront Student Disclosure:** Students are explicitly informed on the test lobby and solve screen when AI code assessment and integrity telemetry are active, along with the exact Execution vs. AI score weighting (e.g., `80% Test Cases / 20% AI Judge`).
2. **Configurable Weighting & Kill-Switch:** Teachers can set AI weight to `0%` per problem, and Admins can disable AI platform-wide with one toggle.
3. **Automatic Disagreement Escalation:** Whenever deterministic test results and the AI Judge diverge (e.g., `100% AC` on tests but AI detects `HARDCODED_OUTPUT` or `likely_incorrect`, or $|S_{\text{exec}} - S_{\text{ai}}| \ge 40$, or AI service fallback), the submission is flagged into the Teacher's moderation queue.
4. **Teacher Final Authority:** No score or AI comment reaches a student until the Teacher explicitly releases results, and the Teacher can override any score and edit/replace feedback (with every override audited in `audit_logs`).

---

## 4. Privacy and Data Minimization

### 4.1 Outbound LLM Payload Audit
| Data Element | Sent to LLM Provider? | Enforcement Mechanism |
| :--- | :---: | :--- |
| Student Name, Email, User ID, IP Address | **NEVER** | Payload DTO accepts only `source_code` and `language`; no `User` relation passed to AI worker |
| Hidden Test Inputs & Expected Outputs | **NEVER** | AI worker queries summary counts (`passed_count`, `total_count`) and `WHERE is_public = TRUE` outcomes only |
| Problem Statement, Constraints & Marking Notes | **YES** | Required grading context |
| Student Source Code & Language | **YES** | Wrapped inside `<untrusted_student_code>` delimiters (stripped of system metadata) |

---

## 5. Academic Integrity Controls

- **Learning vs. Cheating Balance:**
  - *AI Hints (when enabled):* Capped per problem, logged for teacher visibility, and prompt-restricted to conceptual nudges without runnable solution blocks.
  - *Delayed AI Feedback:* Detailed AI code review and complexity critique remain hidden until the test window closes and the Teacher releases results.
  - *Transparent Integrity Monitoring:* Client-side listeners record tab switches (`visibilitychange`), window focus loss (`blur`), clipboard paste events (character count), and fullscreen exits **only after clear student notice** upon entering a timed test. Signals inform teacher review rather than issuing automated zero-tolerance penalties (preventing false positives from OS notifications or accessibility tools).

---

## 6. Sandbox Threat Model

| Attack Vector / Malicious Submission | Security Control Layer(s) | Resulting Platform Verdict & State |
| :--- | :--- | :--- |
| **Infinite CPU / Sleep Loop** (`while(1){}`) | `--cpus=1.0`, `ulimit -t`, Runner monotonic wall-clock timer + `docker rm -f` | Clean `TLE`; sibling containers unaffected |
| **Fork Bomb** (`:(){ :|:& };:` / `os.fork()`) | `--pids-limit=64` cgroup PID ceiling + container destroy | Fork fails with `EAGAIN` $\rightarrow$ `RE`/`TLE`; host PID table protected |
| **Memory & Swap Exhaustion** (`malloc(4GB)`) | `--memory=<limit>m --memory-swap=<limit>m` (zero swap headroom) | Cgroup OOM killer terminates container $\rightarrow$ `MLE` |
| **Stdout / Log Flood** (`while(1) puts("A")`) | Runner pipe reader truncates at `MAX_OUTPUT_BYTES` (`2 MB`) and kills container | Clean `OLE`; worker memory & PostgreSQL protected |
| **Filesystem Tampering / Disk Fill** | `--read-only` rootfs + bounded `--tmpfs /workspace:rw,nosuid,nodev,size=32m` | Writes to `/` fail (`EROFS`); `/workspace` caps at `32 MB` (`ENOSPC` $\rightarrow$ `RE`) |
| **Test Case / Secret Snooping** | Zero test files or env secrets inside container; `stdin` pipe only; outside comparison | Nothing sensitive exists inside container filesystem or `env` |
| **Internal DB / Internet Access** | `--network=none` | Zero network interfaces except loopback; all sockets fail (`ENETUNREACH`) |
| **Privilege Escalation / Kernel Syscalls** | Non-root `UID 10001`, `--cap-drop=ALL`, `--security-opt=no-new-privileges:true` | `setuid`, `mount`, `ptrace`, raw sockets blocked |
| **Web App Compromise $\rightarrow$ Docker Escape** | Web & Worker have **zero Docker socket access**; isolated `runner` + restricted socket proxy | Web RCE cannot spawn privileged host-mounted containers |
| **Prompt Injection in Code Comments** | `<untrusted_student_code>` XML sandboxing + strict JSON schema + disagreement flagging | Injection ignored & flagged as `PROMPT_INJECTION_OR_CHEAT_ATTEMPT` |

---

## 7. Security Audit Summary (OWASP ZAP & Static Analysis)

### 7.1 Vulnerability Scanning Overview
- **Dynamic Application Security Testing (DAST):** OWASP ZAP Baseline Scan against running `docker compose` stack.
- **Container & Dependency Scanning:** Trivy image/FS scan + `npm audit` / `pip-audit` in GitHub Actions CI.
- **Automated Abuse Tests:** Parameterized SQLi tests, Markdown Stored-XSS (`DOMPurify`/safe AST) tests, CSRF token enforcement, vertical RBAC & horizontal IDOR suites, and login/submission rate-limit suites.

### 7.2 Findings & Remediations Log
*(Populate after running Phase 9 scans)*

| Scan Tool | Finding / Alert | Severity | Root Cause | Remediation Applied | Re-Scan Status |
| :--- | :--- | :---: | :--- | :--- | :---: |
| OWASP ZAP | `[e.g., Missing Content-Security-Policy / X-Frame-Options Header]` | Medium | Default reverse-proxy/app headers | Added strict `CSP`, `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`, `Referrer-Policy` | `PASS` |
| Trivy | `[e.g., Base image OS package CVE]` | High | Unpinned base distro layer | Upgraded to patched slim image & multi-stage minimal runtime | `PASS` |
| SAST / Manual | `[e.g., Markdown XSS vector in problem statement preview]` | High | Raw HTML allowed in Markdown parser | Disabled raw HTML & added strict HTML sanitization allowlist | `PASS` |

---

## Required Report Attachments Checklist
- [ ] **Attachment A:** OWASP ZAP Baseline Scan Report (`docs/reports/zap_baseline_report.html` / `.md`)
- [ ] **Attachment B:** 50-Concurrent-User Simulation Performance & Correctness Report (`docs/reports/simulation_50_users_report.md`)
