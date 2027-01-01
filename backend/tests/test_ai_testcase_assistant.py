import json
from datetime import timedelta

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.db.base import utcnow
from app.models.ai import AIEvaluation, AIHintLog
from app.models.enums import AIJudgeStatus, ProblemStatus, SubmissionStatus, UserRole, Verdict
from app.models.problem import Problem, ReferenceSolution, TestCase
from app.models.submission import Submission
from app.models.test import Test, TestEnrollment, TestProblem
from app.services.llm_client import LLMResponse
from app.services.settings_service import get_or_create_platform_settings
from tests.conftest import create_user_in_db, login_and_get_csrf


def test_ai_testcase_assistant_uses_runner_outputs_and_enforces_rbac(
    client: TestClient, db_session: Session, monkeypatch
) -> None:
    create_user_in_db(db_session, email="t.ai@example.com", full_name="Teacher AI", role=UserRole.TEACHER)
    create_user_in_db(db_session, email="s.ai@example.com", full_name="Student AI", role=UserRole.STUDENT)

    prob = Problem(
        title="Add Pair",
        slug="add-pair-ai",
        statement_md="Print a + b.",
        input_format_md="Two integers a and b.",
        constraints_md="-10^9 <= a, b <= 10^9",
        status=ProblemStatus.PUBLISHED,
        reference_verified_at=utcnow(),
    )
    db_session.add(prob)
    db_session.flush()

    # Without reference solution -> 422
    t_csrf = login_and_get_csrf(client, email="t.ai@example.com")
    r_no_ref = client.post(
        f"/api/problems/{prob.id}/ai-testcases/generate",
        json={"count": 2},
        headers={"X-CSRF-Token": t_csrf},
    )
    assert r_no_ref.status_code == 422

    db_session.add(
        ReferenceSolution(
            problem_id=prob.id,
            language="python",
            source_code="a,b=map(int,input().split());print(a+b)",
            last_verified_verdict=Verdict.AC,
            verified_at=utcnow(),
        )
    )
    db_session.commit()
    db_session.expire(prob)

    # LLM proposes 2 inputs (one valid, one triggering RE in runner); expected output MUST come from runner.
    def _fake_llm(**_kwargs):
        return LLMResponse(
            text=json.dumps(
                {
                    "proposed_cases": [
                        {
                            "category": "NEGATIVE_OR_ZERO",
                            "rationale": "Zero plus negative edge.",
                            "stdin_input": "0 -7\n",
                            "suggested_visibility": "HIDDEN",
                        },
                        {
                            "category": "TRICKY_CORNER_CASE",
                            "rationale": "Bad malformed input.",
                            "stdin_input": "BAD INPUT\n",
                            "suggested_visibility": "HIDDEN",
                        },
                    ]
                }
            ),
            model_name="mock-tc",
            latency_ms=4,
        )

    def _fake_runner(**kwargs):
        results = []
        for c in kwargs["cases"]:
            if "BAD" in c["stdin"]:
                results.append({"case_id": c["case_id"], "status": "RE", "stdout": ""})
            else:
                a, b = map(int, c["stdin"].split())
                results.append(
                    {
                        "case_id": c["case_id"],
                        "status": "OK",
                        "stdout": f"{a + b}\n",
                        "time_ms": 11,
                        "memory_kb": 100,
                    }
                )
        return {"compile_status": "OK", "results": results}

    monkeypatch.setattr("app.api.problems.ai_assistant.call_llm", _fake_llm)
    monkeypatch.setattr("app.api.problems.ai_assistant.call_runner", _fake_runner)

    r_gen = client.post(
        f"/api/problems/{prob.id}/ai-testcases/generate",
        json={"count": 2, "focus": "negative"},
        headers={"X-CSRF-Token": t_csrf},
    )
    assert r_gen.status_code == 200, r_gen.text
    body = r_gen.json()
    assert len(body["candidates"]) == 1
    assert body["candidates"][0]["expected_output"] == "-7\n"
    assert body["discarded_count"] == 1

    # Approve persists TestCase and reverts PUBLISHED -> DRAFT for re-verification
    r_app = client.post(
        f"/api/problems/{prob.id}/ai-testcases/approve",
        json={
            "cases": [
                {
                    "input_text": body["candidates"][0]["stdin_input"],
                    "expected_output_text": body["candidates"][0]["expected_output"],
                    "is_public": False,
                    "weight": 1.0,
                    "explanation": "Zero + negative",
                }
            ]
        },
        headers={"X-CSRF-Token": t_csrf},
    )
    assert r_app.status_code == 201
    assert r_app.json()["problem_status"] == "DRAFT"
    assert db_session.query(TestCase).filter_by(problem_id=prob.id).count() == 1

    # Kill-switch blocks generate (503)
    cfg = get_or_create_platform_settings(db_session)
    cfg.ai_enabled = False
    db_session.commit()
    db_session.expire(prob)
    r_off = client.post(
        f"/api/problems/{prob.id}/ai-testcases/generate",
        json={"count": 2},
        headers={"X-CSRF-Token": t_csrf},
    )
    assert r_off.status_code == 503

    # Student RBAC blocked (403)
    s_csrf = login_and_get_csrf(client, email="s.ai@example.com")
    r_forbid = client.post(
        f"/api/problems/{prob.id}/ai-testcases/generate",
        json={"count": 2},
        headers={"X-CSRF-Token": s_csrf},
    )
    assert r_forbid.status_code == 403


def test_student_hint_rate_limit_and_staff_ai_evaluation_routes(
    client: TestClient, db_session: Session
) -> None:
    teacher = create_user_in_db(db_session, email="t2.ai@example.com", full_name="Teacher 2", role=UserRole.TEACHER)
    student = create_user_in_db(db_session, email="s2.ai@example.com", full_name="Student 2", role=UserRole.STUDENT)

    prob = Problem(
        title="Double It",
        slug="double-it-ai",
        statement_md="Print 2 * n.",
        status=ProblemStatus.PUBLISHED,
    )
    db_session.add(prob)
    db_session.flush()

    now = utcnow()
    test = Test(
        creator_id=teacher.id,
        title="AI Hint Test",
        opens_at=now - timedelta(minutes=5),
        closes_at=now + timedelta(hours=1),
        duration_minutes=60,
        allowed_languages=["python"],
        access_code="AIHINT1",
    )
    db_session.add(test)
    db_session.flush()
    db_session.add(TestProblem(test_id=test.id, problem_id=prob.id, display_order=0))
    db_session.add(
        TestEnrollment(
            test_id=test.id,
            student_id=student.id,
            started_at=now - timedelta(minutes=1),
            expires_at=now + timedelta(minutes=59),
        )
    )
    sub = Submission(
        student_id=student.id,
        test_id=test.id,
        problem_id=prob.id,
        language="python",
        source_code="print(int(input()) * 2)",
        status=SubmissionStatus.FINISHED,
        verdict=Verdict.AC,
        passed_count=2,
        total_count=2,
        flagged_for_review=True,
        flag_reason="AI_JUDGE_UNAVAILABLE",
    )
    db_session.add(sub)
    db_session.flush()
    db_session.add(
        AIEvaluation(
            submission_id=sub.id,
            status=AIJudgeStatus.UNAVAILABLE,
            error_message="Simulated outage",
        )
    )
    db_session.commit()
    db_session.expire(prob)

    # Student hint rate limit: max 2 per problem, 3rd -> 429
    s_csrf = login_and_get_csrf(client, email="s2.ai@example.com")
    for idx in (1, 2):
        r_hint = client.post(
            f"/api/student/tests/{test.id}/problems/{prob.id}/hint",
            json={"language": "python", "source_code": "print(0)"},
            headers={"X-CSRF-Token": s_csrf},
        )
        assert r_hint.status_code == 200
        assert r_hint.json()["hints_used"] == idx
        assert r_hint.json()["hints_remaining"] == 2 - idx

    r_limit = client.post(
        f"/api/student/tests/{test.id}/problems/{prob.id}/hint",
        json={"language": "python", "source_code": "print(0)"},
        headers={"X-CSRF-Token": s_csrf},
    )
    assert r_limit.status_code == 429
    assert db_session.query(AIHintLog).filter_by(student_id=student.id).count() == 2

    # Teacher inspects AI evaluation and retries it
    t_csrf = login_and_get_csrf(client, email="t2.ai@example.com")
    r_list = client.get(f"/api/tests/{test.id}/submissions")
    assert r_list.status_code == 200
    assert r_list.json()[0]["ai_status"] == "UNAVAILABLE"
    assert r_list.json()[0]["flagged_for_review"] is True

    r_get = client.get(f"/api/tests/{test.id}/submissions/{sub.id}/ai-evaluation")
    assert r_get.status_code == 200
    assert r_get.json()["status"] == "UNAVAILABLE"

    r_retry = client.post(
        f"/api/tests/{test.id}/submissions/{sub.id}/ai-retry",
        headers={"X-CSRF-Token": t_csrf},
    )
    assert r_retry.status_code == 200
    assert r_retry.json()["status"] == "PENDING"
