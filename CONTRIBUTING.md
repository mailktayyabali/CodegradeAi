# Team Contribution & Git Workflow Guide

Per **Section 1** and **Section 9**, this project is built by a team of **exactly two students**, working strictly through feature branches, pull requests, and balanced commits from both team members.

---

## 1. Branching & Commit Convention

- **Protected Main Branch:** `main` must always build cleanly via `docker compose up` and pass CI. Never push directly to `main`.
- **Feature Branches:** Create short-lived branches per phase task:
  - `feat/phase0-docker-skeleton`
  - `feat/phase1-auth-rbac`
  - `feat/phase2-sandbox-runner`
  - `fix/hidden-stderr-redaction`
  - `test/phase8-50-user-simulation`
- **Conventional Commits:**
  - `feat(runner): enforce pids-limit and read-only rootfs in sandbox`
  - `fix(submissions): redact hidden test stderr on runtime error`
  - `test(leak): add sentinel crawler across student endpoints`
  - `docs(ai-log): record case study #2 on raw stderr leak`

---

## 2. Mandatory Pull Request Checklist

Before merging any Pull Request, the reviewing teammate must verify every item below:

- [ ] **No Secrets Committed:** Zero API keys, SMTP passwords, session secrets, or hardcoded admin credentials exist in code, Dockerfiles, or seed scripts (`.env.example` updated if new env vars were added).
- [ ] **Server-Side RBAC & IDOR Verified:** Every new or modified API endpoint enforces role checks (`ADMIN` / `TEACHER` / `STUDENT`) and ownership checks on the server.
- [ ] **Zero Hidden Test Data Exposure:** Student DTOs, logs, error payloads, sandbox mounts, and LLM payloads cannot leak hidden test `input` or `expected_output`.
- [ ] **Container Compatibility:** Changes build and run cleanly inside `docker compose up --build` (no host-only dependencies).
- [ ] **Tests Added & Passing:** Unit/integration tests cover new logic and backend line coverage stays $\ge 70\%$.
- [ ] **Living Deliverables Updated:**
  - Significant AI usage (and any wrong/insecure AI suggestions caught!) appended to [docs/AI_USAGE_LOG.md](file:///d:/CodegradeAi/docs/AI_USAGE_LOG.md).
  - New verification scenarios updated in [docs/TEST_CASE_DOCUMENT.md](file:///d:/CodegradeAi/docs/TEST_CASE_DOCUMENT.md).
