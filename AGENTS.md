---
description: Mandatory team rules for all AI coding agents working on CodeGrade AI — side-by-side documentation updates, decision rationale logging (including rejected alternatives), security guardrails, and code hygiene.
---

# CodeGrade AI — Team AI Agent Rules (`AGENTS.md`)

Every AI coding agent working in this repository (for **both** team members) **MUST** follow these rules on every task, feature, bug fix, or refactor.

---

## 1. Mandatory Side-by-Side Documentation Rule (No Exceptions)

Do **not** finish a task or open a PR with code changes alone. Update every relevant living document **side by side in the same turn/commit**:

| When You Change... | You MUST Also Update... |
| :--- | :--- |
| Any architectural, library, schema, security, API, UI, or workflow choice | `docs/DECISIONS.md` (`ADR-XXX`) |
| Any feature status, endpoint, UI route, or test coverage | `docs/FEATURES.md` |
| Any significant AI-assisted implementation, bug fix, or caught AI mistake | `docs/AI_USAGE_LOG.md` (Chronological Entry + Case Studies when AI was wrong/insecure) |
| Any test added, executed, or fixed | `docs/TEST_CASE_DOCUMENT.md` |
| Setup commands, ports, env vars, DB schema, or screen flows | `README.md`, `.env.example`, `docs/ARCHITECTURE_AND_SANDBOX.md`, `docs/PRD.md`, or `PROJECT_PLAN.md` |

---

## 2. Mandatory Decision Logging Format (`docs/DECISIONS.md`)

Whenever you make a non-trivial technical or product decision, append a numbered `ADR-XXX` entry in `docs/DECISIONS.md` (and add it to the Decision Index table at the top). Every decision entry **MUST explicitly document**:

1. **Step / Action Taken:** What exact step, design, or code change was implemented.
2. **Reason Behind the Decision (Why Taken):** Why this approach was chosen (security, correctness, maintainability, performance, or course requirement).
3. **Alternatives & Actions Not Taken (and Why Rejected):** Every other realistic option or action that was considered and the **specific reason each alternative was NOT taken** (e.g., security risk, runtime failure, added bloat, incompatible with Docker/Python/Next.js).
4. **Trade-offs / Risks & Files Affected:** Known limitations and exact files modified.

---

## 3. Non-Negotiable Engineering & Security Standards

- **Zero Extra / Useless Code:** Implement only what the current phase requires; reuse existing Phase 1–3 services (`runner_client`, `comparators`, `verdict_service`, `audit_service`, `email_service`, `problem_service`) instead of duplicating logic.
- **Zero Secrets in Git:** Never commit `.env`, API keys, or hardcoded passwords. Keep `.env.example` updated.
- **Server-Side RBAC & CSRF Always:** Enforce `require_roles(...)` and `require_csrf` on every mutating authenticated endpoint—never rely on hiding UI buttons.
- **Zero Hidden Test Case Leaks:** Never return hidden `input_text`, `expected_output_text`, hidden `actual_output`, `reference_solution`, or `judge_marking_notes` in student DTOs, student error responses, sandbox files, or outbound LLM payloads.
- **Docker Socket Isolation:** Neither `backend` nor `worker` may ever mount `/var/run/docker.sock`.
- **XSS-Safe UI:** Never use `dangerouslySetInnerHTML` for user/teacher/student content (use `MarkdownPreview` or safe React rendering).
- **Verify Before Finishing:** Run `ruff check app tests` and `pytest` on `backend/` (keep coverage `>= 70%`), `pytest` on `runner/` when runner changes, and `npm run lint` + `npm run build` on `frontend/` when frontend changes.
