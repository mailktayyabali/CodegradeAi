import json
import threading
import uuid

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import func
from sqlalchemy.orm import Session, selectinload

import app.api.tests as tests_pkg
from app.api.deps import ensure_utc, get_client_ip, get_current_user, require_csrf, require_roles
from app.api.tests.helpers import (
    compute_problem_progress_map,
    ensure_problem_in_test,
    has_in_flight_submission,
    load_test_or_404,
    to_student_submission_out,
    to_student_test_summary,
)
from app.core.config import get_settings
from app.core.rate_limit import rate_limiter
from app.core.security import verify_password
from app.db.base import utcnow
from app.db.session import get_db
from app.models.ai import AIHintLog
from app.models.enums import EmailTemplateType, ProblemStatus, UserRole, Verdict
from app.models.problem import Problem
from app.models.submission import Submission
from app.models.test import CodeDraft, IntegrityEvent, Test, TestEnrollment
from app.models.user import User, UserSession
from app.schemas.ai import StudentHintRequest, StudentHintResponse
from app.schemas.auth import MessageResponse
from app.schemas.problem import PublicTestCaseOut, StarterCodeOut, StudentProblemDetailOut
from app.schemas.test import (
    DraftOut,
    DraftUpsertRequest,
    IntegrityEventCreate,
    RunCaseResultOut,
    RunCodeRequest,
    RunCodeResponse,
    StudentEnrollmentOut,
    StudentJoinRequest,
    StudentProblemInTestOut,
    StudentSubmissionOut,
    StudentTestDetailOut,
    StudentTestProblemStatusOut,
    StudentTestSummaryOut,
    SubmitCodeRequest,
)
from app.services.ai_testcase_assistant import HINT_PROMPT_VERSION, generate_student_hint
from app.services.comparators import compare_outputs
from app.services.email_service import enqueue_email
from app.services.judge_worker import enqueue_submission
from app.services.llm_client import LLMProviderError, call_llm
from app.services.problem_service import get_public_test_cases
from app.services.runner_client import call_runner
from app.services.settings_service import get_or_create_platform_settings
from app.services.test_service import compute_effective_deadline, is_enrollment_active

MAX_INTEGRITY_METADATA_BYTES = 2048
MAX_CONCURRENT_RUNS = 8
RUN_MAX_TIMEOUT_S = 30.0
_RUN_SEMAPHORE = threading.BoundedSemaphore(MAX_CONCURRENT_RUNS)

router = APIRouter(
    prefix="/api/student",
    tags=["tests-student"],
    dependencies=[Depends(require_roles(UserRole.STUDENT))],
)


def _get_enrollment_or_403(
    db: Session,
    test_id: uuid.UUID,
    student_id: uuid.UUID,
    *,
    for_update: bool = False,
) -> TestEnrollment:
    query = db.query(TestEnrollment).filter(
        TestEnrollment.test_id == test_id, TestEnrollment.student_id == student_id
    )
    if for_update:
        query = query.with_for_update()
    enrollment = query.first()
    if enrollment is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not enrolled in this test.",
        )
    return enrollment


def _validate_allowed_lang(test: Test, language: str) -> str:
    lang = language.strip().lower()
    allowed = {entry.lower() for entry in (test.allowed_languages or [])}
    if lang not in allowed:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=f"Language '{lang}' is not allowed in this test.",
        )
    return lang


@router.get("/tests", response_model=list[StudentTestSummaryOut])
def list_student_tests(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[StudentTestSummaryOut]:
    now = utcnow()
    rows = (
        db.query(TestEnrollment, Test)
        .join(Test, Test.id == TestEnrollment.test_id)
        .options(selectinload(Test.problems))
        .filter(TestEnrollment.student_id == user.id)
        .order_by(Test.opens_at.desc())
        .all()
    )
    return [to_student_test_summary(test, enrollment, now) for enrollment, test in rows]


@router.post("/tests/join", response_model=StudentTestSummaryOut)
def join_test_with_code(
    payload: StudentJoinRequest,
    request: Request,
    auth: tuple[UserSession, User] = Depends(require_csrf),
    db: Session = Depends(get_db),
) -> StudentTestSummaryOut:
    _, user = auth
    redis_client = tests_pkg.get_redis_client()
    allowed, _ = rate_limiter.check_and_increment(
        f"rl:join-test:{user.id}:{get_client_ip(request)}",
        limit=15,
        window_seconds=300,
        redis_client=redis_client,
    )
    if not allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many join attempts. Please wait a few minutes.",
        )

    code = payload.access_code.strip().upper()
    test = (
        db.query(Test)
        .options(selectinload(Test.problems))
        .filter(Test.access_code == code)
        .first()
    )
    if test is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No test found for that access code.",
        )

    now = utcnow()
    if now > ensure_utc(test.closes_at):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This test window has already closed.",
        )

    if test.access_password_hash:
        if not payload.access_password or not verify_password(
            payload.access_password, test.access_password_hash
        ):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Invalid test access password.",
            )

    enrollment = (
        db.query(TestEnrollment)
        .filter(TestEnrollment.test_id == test.id, TestEnrollment.student_id == user.id)
        .first()
    )
    if enrollment is None:
        enrollment = TestEnrollment(test_id=test.id, student_id=user.id)
        db.add(enrollment)
        db.commit()
        db.refresh(enrollment)

    return to_student_test_summary(test, enrollment, now)


@router.post("/tests/{test_id}/start", response_model=StudentEnrollmentOut)
def start_test_attempt(
    test_id: uuid.UUID,
    auth: tuple[UserSession, User] = Depends(require_csrf),
    db: Session = Depends(get_db),
) -> StudentEnrollmentOut:
    _, user = auth
    test = load_test_or_404(db, test_id)
    enrollment = _get_enrollment_or_403(db, test.id, user.id, for_update=True)
    now = utcnow()

    if now < ensure_utc(test.opens_at):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This test has not opened yet.",
        )
    if enrollment.submitted_at is not None:
        return StudentEnrollmentOut.model_validate(enrollment)

    if enrollment.started_at is None:
        if now >= ensure_utc(test.closes_at):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="This test has already closed.",
            )
        enrollment.started_at = now
        enrollment.expires_at = compute_effective_deadline(test, now)
        db.commit()
        db.refresh(enrollment)

    return StudentEnrollmentOut.model_validate(enrollment)


@router.get("/tests/{test_id}", response_model=StudentTestDetailOut)
def get_student_test_detail(
    test_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> StudentTestDetailOut:
    now = utcnow()
    test = load_test_or_404(db, test_id)
    enrollment = _get_enrollment_or_403(db, test.id, user.id)

    problem_items: list[StudentTestProblemStatusOut] = []
    if now >= ensure_utc(test.opens_at):
        progress_map = compute_problem_progress_map(db, user.id, test.id)
        prob_ids = [tp.problem_id for tp in test.problems]
        probs_by_id = (
            {p.id: p for p in db.query(Problem).filter(Problem.id.in_(prob_ids)).all()}
            if prob_ids
            else {}
        )
        for tp in sorted(test.problems, key=lambda item: item.display_order):
            prob = probs_by_id.get(tp.problem_id)
            if prob is None or prob.status != ProblemStatus.PUBLISHED:
                continue
            prog, cnt = progress_map.get(prob.id, ("NOT_ATTEMPTED", 0))
            problem_items.append(
                StudentTestProblemStatusOut(
                    problem_id=prob.id,
                    title=prob.title,
                    difficulty=prob.difficulty,
                    display_order=tp.display_order,
                    marks=tp.marks_override if tp.marks_override is not None else prob.total_marks,
                    progress=prog,
                    submission_count=cnt,
                )
            )

    base = to_student_test_summary(test, enrollment, now)
    return StudentTestDetailOut(**base.model_dump(), problems=problem_items)


@router.get(
    "/tests/{test_id}/problems/{problem_id}",
    response_model=StudentProblemInTestOut,
)
def get_problem_in_test(
    test_id: uuid.UUID,
    problem_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> StudentProblemInTestOut:
    now = utcnow()
    test = load_test_or_404(db, test_id)
    enrollment = _get_enrollment_or_403(db, test.id, user.id)
    if now < ensure_utc(test.opens_at):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This test has not opened yet.",
        )
    ensure_problem_in_test(db, test.id, problem_id)

    problem = (
        db.query(Problem)
        .options(selectinload(Problem.starter_codes))
        .filter(Problem.id == problem_id, Problem.status == ProblemStatus.PUBLISHED)
        .first()
    )
    if problem is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Problem not found.")

    public_cases = get_public_test_cases(db, problem.id)
    drafts = (
        db.query(CodeDraft)
        .filter(
            CodeDraft.student_id == user.id,
            CodeDraft.test_id == test.id,
            CodeDraft.problem_id == problem.id,
        )
        .all()
    )
    sub_count = (
        db.query(func.count(Submission.id))
        .filter(
            Submission.student_id == user.id,
            Submission.test_id == test.id,
            Submission.problem_id == problem.id,
        )
        .scalar()
        or 0
    )
    in_flight = has_in_flight_submission(db, user.id, test.id, problem.id)

    return StudentProblemInTestOut(
        problem=StudentProblemDetailOut(
            id=problem.id,
            title=problem.title,
            slug=problem.slug,
            statement_md=problem.statement_md,
            input_format_md=problem.input_format_md,
            output_format_md=problem.output_format_md,
            constraints_md=problem.constraints_md,
            difficulty=problem.difficulty,
            tags=list(problem.tags or []),
            time_limit_ms=problem.time_limit_ms,
            memory_limit_mb=problem.memory_limit_mb,
            total_marks=problem.total_marks,
            comparison_mode=problem.comparison_mode,
            starter_codes=[StarterCodeOut.model_validate(s) for s in problem.starter_codes],
            public_test_cases=[PublicTestCaseOut.model_validate(tc) for tc in public_cases],
        ),
        allowed_languages=list(test.allowed_languages or []),
        drafts=[DraftOut.model_validate(d) for d in drafts],
        submission_count=int(sub_count),
        max_submissions_per_problem=test.max_submissions_per_problem,
        in_flight_submission_id=in_flight,
        server_time=now,
        expires_at=enrollment.expires_at,
    )


@router.put("/tests/{test_id}/problems/{problem_id}/draft", response_model=DraftOut)
def save_draft(
    test_id: uuid.UUID,
    problem_id: uuid.UUID,
    payload: DraftUpsertRequest,
    auth: tuple[UserSession, User] = Depends(require_csrf),
    db: Session = Depends(get_db),
) -> DraftOut:
    _, user = auth
    test = load_test_or_404(db, test_id)
    enrollment = _get_enrollment_or_403(db, test.id, user.id)
    if not is_enrollment_active(test, enrollment):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Test attempt is not currently active.",
        )
    ensure_problem_in_test(db, test.id, problem_id)
    lang = _validate_allowed_lang(test, payload.language)

    draft = (
        db.query(CodeDraft)
        .filter(
            CodeDraft.student_id == user.id,
            CodeDraft.test_id == test.id,
            CodeDraft.problem_id == problem_id,
            CodeDraft.language == lang,
        )
        .first()
    )
    now = utcnow()
    if draft is None:
        draft = CodeDraft(
            student_id=user.id,
            test_id=test.id,
            problem_id=problem_id,
            language=lang,
            source_code=payload.source_code,
            updated_at=now,
        )
        db.add(draft)
    else:
        draft.source_code = payload.source_code
        draft.updated_at = now
    db.commit()
    db.refresh(draft)
    return DraftOut.model_validate(draft)


@router.post("/tests/{test_id}/problems/{problem_id}/run", response_model=RunCodeResponse)
def run_public_and_custom(
    test_id: uuid.UUID,
    problem_id: uuid.UUID,
    payload: RunCodeRequest,
    auth: tuple[UserSession, User] = Depends(require_csrf),
    db: Session = Depends(get_db),
) -> RunCodeResponse:
    _, user = auth
    test = load_test_or_404(db, test_id)
    enrollment = _get_enrollment_or_403(db, test.id, user.id)
    if not is_enrollment_active(test, enrollment):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Test attempt is not currently active.",
        )
    ensure_problem_in_test(db, test.id, problem_id)
    lang = _validate_allowed_lang(test, payload.language)

    cfg = get_or_create_platform_settings(db)
    allowed, _ = rate_limiter.check_and_increment(
        f"rl:run:{user.id}",
        limit=max(1, cfg.max_runs_per_minute),
        window_seconds=60,
        redis_client=tests_pkg.get_redis_client(),
    )
    if not allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Rate limit exceeded ({cfg.max_runs_per_minute} runs/minute).",
        )

    problem = db.get(Problem, problem_id)
    if problem is None or problem.status != ProblemStatus.PUBLISHED:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Problem not found.")

    # Security boundary: Run queries PUBLIC test cases only — never hidden cases.
    public_cases = get_public_test_cases(db, problem.id)
    runner_cases: list[dict[str, str]] = []
    meta_by_id: dict[str, tuple[str, bool, str, str | None]] = {}

    for idx, tc in enumerate(public_cases, start=1):
        cid = f"pub-{idx}"
        runner_cases.append({"case_id": cid, "stdin": tc.input_text})
        meta_by_id[cid] = (f"Public #{idx}", False, tc.input_text, tc.expected_output_text)

    if payload.custom_input is not None:
        runner_cases.append({"case_id": "custom", "stdin": payload.custom_input})
        meta_by_id["custom"] = ("Custom Input", True, payload.custom_input, None)

    if not runner_cases:
        runner_cases.append({"case_id": "custom", "stdin": ""})
        meta_by_id["custom"] = ("Custom Input", True, "", None)

    if not _RUN_SEMAPHORE.acquire(blocking=False):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Runner is currently busy with other test runs. Please retry shortly.",
        )
    try:
        raw_resp = call_runner(
            language=lang,
            source_code=payload.source_code,
            cases=runner_cases,
            time_limit_ms=problem.time_limit_ms,
            memory_limit_mb=problem.memory_limit_mb,
            stop_on_first_fail=False,
            max_timeout_s=RUN_MAX_TIMEOUT_S,
        )
    finally:
        _RUN_SEMAPHORE.release()
    compile_status = str(raw_resp.get("compile_status", "OK"))
    compile_output = str(raw_resp.get("compile_output") or "")
    if compile_status in {"CE", "IE"}:
        return RunCodeResponse(
            compile_status=compile_status,
            compile_output=compile_output,
            results=[],
        )

    raw_by_id = {str(r.get("case_id")): r for r in (raw_resp.get("results") or [])}
    out_items: list[RunCaseResultOut] = []
    for rc in runner_cases:
        cid = rc["case_id"]
        label, is_custom, inp_text, expected_out = meta_by_id[cid]
        res = raw_by_id.get(cid, {"status": "IE"})
        raw_status = str(res.get("status", "IE"))
        actual_out = str(res.get("stdout") or "")
        stderr = str(res.get("stderr") or "")[:4096]
        if raw_status == "OK":
            if is_custom or expected_out is None:
                verdict = Verdict.AC
            else:
                matched = compare_outputs(
                    actual_out,
                    expected_out,
                    mode=problem.comparison_mode,
                    float_tolerance=problem.float_tolerance,
                )
                verdict = Verdict.AC if matched else Verdict.WA
        else:
            verdict = Verdict(raw_status) if raw_status in Verdict.__members__ else Verdict.IE

        out_items.append(
            RunCaseResultOut(
                label=label,
                is_custom=is_custom,
                verdict=verdict,
                input_text=inp_text,
                expected_output=expected_out,
                actual_output=actual_out,
                stderr=stderr,
                time_ms=int(res.get("time_ms") or 0),
                memory_kb=int(res.get("memory_kb") or 0),
            )
        )

    return RunCodeResponse(compile_status="OK", compile_output="", results=out_items)


@router.post(
    "/tests/{test_id}/problems/{problem_id}/submit",
    response_model=StudentSubmissionOut,
    status_code=status.HTTP_202_ACCEPTED,
)
def submit_solution(
    test_id: uuid.UUID,
    problem_id: uuid.UUID,
    payload: SubmitCodeRequest,
    auth: tuple[UserSession, User] = Depends(require_csrf),
    db: Session = Depends(get_db),
) -> StudentSubmissionOut:
    _, user = auth
    test = load_test_or_404(db, test_id)
    # Lock the enrollment row (FOR UPDATE on PostgreSQL) so concurrent submits serialize cleanly.
    enrollment = _get_enrollment_or_403(db, test.id, user.id, for_update=True)
    if not is_enrollment_active(test, enrollment):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Test attempt is not currently active or time has expired.",
        )
    ensure_problem_in_test(db, test.id, problem_id)
    lang = _validate_allowed_lang(test, payload.language)

    problem = db.get(Problem, problem_id)
    if problem is None or problem.status != ProblemStatus.PUBLISHED:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Problem not found.")

    if has_in_flight_submission(db, user.id, test.id, problem.id) is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="You already have an active submission being judged for this problem.",
        )

    used_count = (
        db.query(func.count(Submission.id))
        .filter(
            Submission.student_id == user.id,
            Submission.test_id == test.id,
            Submission.problem_id == problem.id,
        )
        .scalar()
        or 0
    )
    if int(used_count) >= test.max_submissions_per_problem:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Submission limit reached ({test.max_submissions_per_problem} max).",
        )

    redis_client = tests_pkg.get_redis_client()
    submission = Submission(
        student_id=user.id,
        test_id=test.id,
        problem_id=problem.id,
        language=lang,
        source_code=payload.source_code,
        comparison_mode=problem.comparison_mode,
        float_tolerance=problem.float_tolerance,
        stop_on_first_fail=problem.stop_on_first_fail,
        time_limit_ms=problem.time_limit_ms,
        memory_limit_mb=problem.memory_limit_mb,
    )
    enqueue_submission(db, submission, redis_client=redis_client)
    enqueue_email(
        db,
        recipient_email=user.email,
        template_type=EmailTemplateType.SUBMISSION_RECEIVED,
        context={"full_name": user.full_name, "problem_title": problem.title},
        redis_client=redis_client,
    )
    db.commit()
    db.refresh(submission)
    return to_student_submission_out(submission)


@router.get("/submissions", response_model=list[StudentSubmissionOut])
def list_own_submissions(
    test_id: uuid.UUID | None = None,
    problem_id: uuid.UUID | None = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[StudentSubmissionOut]:
    query = (
        db.query(Submission)
        .options(selectinload(Submission.case_results))
        .filter(Submission.student_id == user.id)
    )
    if test_id is not None:
        query = query.filter(Submission.test_id == test_id)
    if problem_id is not None:
        query = query.filter(Submission.problem_id == problem_id)
    rows = query.order_by(Submission.created_at.desc()).limit(100).all()
    return [to_student_submission_out(sub) for sub in rows]


@router.get("/submissions/{submission_id}", response_model=StudentSubmissionOut)
def get_own_submission(
    submission_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> StudentSubmissionOut:
    # Strict horizontal IDOR guard: only owner can fetch.
    sub = (
        db.query(Submission)
        .options(selectinload(Submission.case_results))
        .filter(Submission.id == submission_id, Submission.student_id == user.id)
        .first()
    )
    if sub is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Submission not found.",
        )
    return to_student_submission_out(sub)


@router.post("/tests/{test_id}/finish", response_model=StudentEnrollmentOut)
def finish_test_attempt(
    test_id: uuid.UUID,
    auth: tuple[UserSession, User] = Depends(require_csrf),
    db: Session = Depends(get_db),
) -> StudentEnrollmentOut:
    _, user = auth
    test = load_test_or_404(db, test_id)
    enrollment = _get_enrollment_or_403(db, test.id, user.id, for_update=True)
    if enrollment.submitted_at is None:
        enrollment.submitted_at = utcnow()
        db.commit()
        db.refresh(enrollment)
    return StudentEnrollmentOut.model_validate(enrollment)


@router.post(
    "/tests/{test_id}/integrity-events",
    response_model=MessageResponse,
    status_code=status.HTTP_201_CREATED,
)
def log_integrity_event(
    test_id: uuid.UUID,
    payload: IntegrityEventCreate,
    auth: tuple[UserSession, User] = Depends(require_csrf),
    db: Session = Depends(get_db),
) -> MessageResponse:
    _, user = auth
    test = load_test_or_404(db, test_id)
    _get_enrollment_or_403(db, test.id, user.id)

    metadata = payload.metadata_json
    if metadata is not None and len(json.dumps(metadata)) > MAX_INTEGRITY_METADATA_BYTES:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Integrity event metadata exceeds 2 KB limit.",
        )

    db.add(
        IntegrityEvent(
            test_id=test.id,
            student_id=user.id,
            problem_id=payload.problem_id,
            event_type=payload.event_type,
            metadata_json=metadata,
        )
    )
    db.commit()
    return MessageResponse(message="Integrity event recorded.")


@router.post(
    "/tests/{test_id}/problems/{problem_id}/hint",
    response_model=StudentHintResponse,
)
def request_student_ai_hint(
    test_id: uuid.UUID,
    problem_id: uuid.UUID,
    payload: StudentHintRequest,
    auth: tuple[UserSession, User] = Depends(require_csrf),
    db: Session = Depends(get_db),
) -> StudentHintResponse:
    """Provide a rate-limited, logged conceptual hint (zero hidden tests or full solutions)."""
    _, user = auth
    cfg = get_or_create_platform_settings(db)
    if not cfg.ai_enabled:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="AI hints are currently disabled by the platform administrator.",
        )

    test = load_test_or_404(db, test_id)
    enrollment = _get_enrollment_or_403(db, test.id, user.id)
    if not is_enrollment_active(test, enrollment):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Test session is not active.",
        )
    ensure_problem_in_test(db, test.id, problem_id)
    problem = db.get(Problem, problem_id)
    if problem is None or problem.status != ProblemStatus.PUBLISHED:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Problem not found.")

    max_hints = max(1, get_settings().ai_hint_max_per_problem)
    used_count = int(
        db.query(func.count(AIHintLog.id))
        .filter(
            AIHintLog.student_id == user.id,
            AIHintLog.test_id == test.id,
            AIHintLog.problem_id == problem.id,
        )
        .scalar()
        or 0
    )
    if used_count >= max_hints:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Hint limit reached ({max_hints} per problem).",
        )

    try:
        model_name, hint_text = generate_student_hint(
            problem,
            language=payload.language,
            source_code=payload.source_code,
            llm_fn=call_llm,
        )
    except LLMProviderError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"AI hint service unavailable: {exc}",
        ) from exc

    db.add(
        AIHintLog(
            student_id=user.id,
            test_id=test.id,
            problem_id=problem.id,
            model_name=model_name,
            prompt_version=HINT_PROMPT_VERSION,
            hint_text=hint_text,
        )
    )
    db.commit()
    used_after = used_count + 1
    return StudentHintResponse(
        hint_text=hint_text,
        hints_used=used_after,
        hints_remaining=max(0, max_hints - used_after),
        max_hints=max_hints,
        prompt_version=HINT_PROMPT_VERSION,
    )
