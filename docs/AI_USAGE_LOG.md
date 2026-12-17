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

### Entry #002 — `[Template: Copy for Next Significant AI Interaction]`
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

### Case Study #1 — `[e.g., Sandbox Mount / Tmpfs Execution or Docker Socket Exposure]`
- **Date & Phase:** `Phase X (YYYY-MM-DD)`
- **AI Tool Used:** `[Tool Name]`
- **Prompt Given:** `[Prompt]`
- **Flawed AI Output:**
  ```text
  [Snippet of insecure or broken AI code]
  ```
- **Vulnerability / Bug Analysis:** `[Why it failed or created a security risk — e.g., mounted test cases inside container, forgot --memory-swap equal to --memory allowing swap thrashing, or left orphan containers on timeout]`
- **How We Detected It:** `[e.g., Malicious memory-bomb / filesystem-hunt test in Phase 2/8]`
- **Verified Fix:**
  ```text
  [Snippet of corrected code]
  ```

### Case Study #2 — `[e.g., Hidden Test Case Leak via Raw Runtime Error / Serializer]`
- **Date & Phase:** `...`
- **AI Tool Used:** `...`
- **Prompt Given:** `...`
- **Flawed AI Output:** `...`
- **Vulnerability / Bug Analysis:** `...`
- **How We Detected It:** `...`
- **Verified Fix:** `...`

### Case Study #3 — `[e.g., Race Condition Allowing Parallel Submissions Bypassing Rate Limit]`
- **Date & Phase:** `...`
- **AI Tool Used:** `...`
- **Prompt Given:** `...`
- **Flawed AI Output:** `...`
- **Vulnerability / Bug Analysis:** `...`
- **How We Detected It:** `...`
- **Verified Fix:** `...`

### Case Study #4 — `[e.g., Prompt Injection Bypass or Unbounded Float Tolerance Comparator Bug]`
- **Date & Phase:** `...`
- **AI Tool Used:** `...`
- **Prompt Given:** `...`
- **Flawed AI Output:** `...`
- **Vulnerability / Bug Analysis:** `...`
- **How We Detected It:** `...`
- **Verified Fix:** `...`

### Case Study #5 — `[e.g., Hallucinated Library Flag / Broken Zombie Process Cleanup]`
- **Date & Phase:** `...`
- **AI Tool Used:** `...`
- **Prompt Given:** `...`
- **Flawed AI Output:** `...`
- **Vulnerability / Bug Analysis:** `...`
- **How We Detected It:** `...`
- **Verified Fix:** `...`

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
