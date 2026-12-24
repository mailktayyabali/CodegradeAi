## Summary
Describe the phase/task implemented and link the relevant requirement/section.

## Mandatory Pull Request Checklist
- [ ] **No Secrets Committed:** Zero API keys, SMTP passwords, session secrets, or hardcoded admin credentials exist in code, Dockerfiles, or seed scripts (`.env.example` updated if new env vars were added).
- [ ] **Server-Side RBAC & IDOR Verified:** Every new or modified API endpoint enforces role checks (`ADMIN` / `TEACHER` / `STUDENT`) and ownership checks on the server.
- [ ] **Zero Hidden Test Data Exposure:** Student DTOs, logs, error payloads, sandbox mounts, and LLM payloads cannot leak hidden test `input` or `expected_output`.
- [ ] **Container Compatibility:** Changes build and run cleanly inside `docker compose up --build` (no host-only dependencies).
- [ ] **Tests & Coverage:** Unit/integration tests cover new logic and backend line coverage stays `>= 70%`.
- [ ] **Living Deliverables & Documentation Sync Updated:**
  - [ ] Feature status/routes synced in `docs/FEATURES.md`.
  - [ ] Architectural / AI decisions logged in `docs/DECISIONS.md` (including step taken, reason taken, and why alternatives/actions were NOT taken — per `AGENTS.md`).
  - [ ] Significant AI interactions (and any wrong/insecure AI suggestions caught) logged in `docs/AI_USAGE_LOG.md`.
  - [ ] New verification scenarios updated in `docs/TEST_CASE_DOCUMENT.md`.
  - [ ] Core specs (`README.md`, `docs/PRD.md`, `docs/ARCHITECTURE_AND_SANDBOX.md`, `PROJECT_PLAN.md`) updated if setup, schema, or routes changed.
