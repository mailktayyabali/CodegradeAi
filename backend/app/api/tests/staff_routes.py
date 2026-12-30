import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.orm import Session, selectinload

import app.api.tests as tests_pkg
from app.api.deps import get_client_ip, require_csrf, require_roles
from app.api.tests.helpers import (
    count_enrollments_by_test,
    load_test_or_404,
    to_test_detail,
    to_test_summary,
    validate_published_problems,
    validate_test_languages,
)
from app.core.security import hash_password
from app.db.base import utcnow
from app.db.session import get_db
from app.models.ai import AIEvaluation
from app.models.enums import EmailTemplateType, UserRole
from app.models.problem import Problem
from app.models.submission import Submission
from app.models.test import CodeDraft, IntegrityEvent, Test, TestEnrollment, TestProblem
from app.models.user import User, UserSession
from app.schemas.admin import PaginatedResponse
from app.schemas.ai import AIEvaluationOut
from app.schemas.test import (
    IntegrityEventOut,
    LiveDraftOut,
    StaffSubmissionSummaryOut,
    TestAssignRequest,
    TestAssignResponse,
    TestCreate,
    TestDetailOut,
    TestSummaryOut,
    TestUpdate,
)
from app.services.ai_judge_service import enqueue_ai_judge, serialize_ai_evaluation
from app.services.audit_service import record_audit
from app.services.email_service import enqueue_email
from app.services.test_service import generate_access_code

router = APIRouter(prefix="/api/tests", tags=["tests-staff"])


@router.get(
    "",
    response_model=PaginatedResponse[TestSummaryOut],
    dependencies=[Depends(require_roles(UserRole.TEACHER, UserRole.ADMIN))],
)
def list_tests(
    search: str | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
) -> PaginatedResponse[TestSummaryOut]:
    query = db.query(Test).options(selectinload(Test.problems))
    if search:
        query = query.filter(Test.title.ilike(f"%{search.strip()}%"))
    total = query.count()
    items = (
        query.order_by(Test.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    enroll_counts = count_enrollments_by_test(db, [t.id for t in items])
    return PaginatedResponse[TestSummaryOut](
        items=[to_test_summary(t, enrollment_count=enroll_counts.get(t.id, 0)) for t in items],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.post(
    "",
    response_model=TestDetailOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_roles(UserRole.TEACHER))],
)
def create_test(
    payload: TestCreate,
    request: Request,
    auth: tuple[UserSession, User] = Depends(require_csrf),
    db: Session = Depends(get_db),
) -> TestDetailOut:
    _, actor = auth
    allowed_langs = validate_test_languages(db, payload.allowed_languages)
    validate_published_problems(db, payload.problems)

    test = Test(
        creator_id=actor.id,
        title=payload.title.strip(),
        description=payload.description,
        opens_at=payload.opens_at,
        closes_at=payload.closes_at,
        duration_minutes=payload.duration_minutes,
        allowed_languages=allowed_langs,
        max_submissions_per_problem=payload.max_submissions_per_problem,
        scoring_mode=payload.scoring_mode,
        aggregation_mode=payload.aggregation_mode,
        wrong_attempt_penalty=payload.wrong_attempt_penalty,
        access_code=generate_access_code(db),
        access_password_hash=(
            hash_password(payload.access_password) if payload.access_password else None
        ),
        show_leaderboard=payload.show_leaderboard,
        show_ai_feedback=payload.show_ai_feedback,
    )
    db.add(test)
    db.flush()

    for idx, prob_cfg in enumerate(payload.problems):
        db.add(
            TestProblem(
                test_id=test.id,
                problem_id=prob_cfg.problem_id,
                display_order=prob_cfg.display_order if prob_cfg.display_order else idx,
                marks_override=prob_cfg.marks_override,
            )
        )

    record_audit(
        db,
        action="TEST_CREATED",
        actor=actor,
        target_type="test",
        target_id=str(test.id),
        metadata={"title": test.title, "access_code": test.access_code},
        ip_address=get_client_ip(request),
    )
    db.commit()
    return to_test_detail(db, load_test_or_404(db, test.id))


@router.get(
    "/{test_id}",
    response_model=TestDetailOut,
    dependencies=[Depends(require_roles(UserRole.TEACHER, UserRole.ADMIN))],
)
def get_test_detail(test_id: uuid.UUID, db: Session = Depends(get_db)) -> TestDetailOut:
    return to_test_detail(db, load_test_or_404(db, test_id))


@router.patch(
    "/{test_id}",
    response_model=TestDetailOut,
    dependencies=[Depends(require_roles(UserRole.TEACHER))],
)
def update_test(
    test_id: uuid.UUID,
    payload: TestUpdate,
    request: Request,
    auth: tuple[UserSession, User] = Depends(require_csrf),
    db: Session = Depends(get_db),
) -> TestDetailOut:
    _, actor = auth
    test = load_test_or_404(db, test_id)
    updates = payload.model_dump(exclude_unset=True)

    new_opens = updates.get("opens_at", test.opens_at)
    new_closes = updates.get("closes_at", test.closes_at)
    if new_closes <= new_opens:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="closes_at must be strictly after opens_at.",
        )

    if "allowed_languages" in updates and updates["allowed_languages"] is not None:
        test.allowed_languages = validate_test_languages(db, updates["allowed_languages"])

    if "problems" in updates and payload.problems is not None:
        validate_published_problems(db, payload.problems)
        db.query(TestProblem).filter(TestProblem.test_id == test.id).delete()
        for idx, prob_cfg in enumerate(payload.problems):
            db.add(
                TestProblem(
                    test_id=test.id,
                    problem_id=prob_cfg.problem_id,
                    display_order=prob_cfg.display_order if prob_cfg.display_order else idx,
                    marks_override=prob_cfg.marks_override,
                )
            )

    if updates.get("clear_access_password"):
        test.access_password_hash = None
    elif "access_password" in updates and updates["access_password"]:
        if len(updates["access_password"]) < 4:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Access password must be at least 4 characters.",
            )
        test.access_password_hash = hash_password(updates["access_password"])

    skip_fields = {"allowed_languages", "problems", "access_password", "clear_access_password"}
    for field, value in updates.items():
        if field in skip_fields:
            continue
        setattr(test, field, value.strip() if field == "title" and isinstance(value, str) else value)

    test.updated_at = utcnow()
    record_audit(
        db,
        action="TEST_UPDATED",
        actor=actor,
        target_type="test",
        target_id=str(test.id),
        metadata={"fields": sorted(updates.keys())},
        ip_address=get_client_ip(request),
    )
    db.commit()
    return to_test_detail(db, load_test_or_404(db, test.id))


@router.post(
    "/{test_id}/assign",
    response_model=TestAssignResponse,
    dependencies=[Depends(require_roles(UserRole.TEACHER))],
)
def assign_students(
    test_id: uuid.UUID,
    payload: TestAssignRequest,
    request: Request,
    auth: tuple[UserSession, User] = Depends(require_csrf),
    db: Session = Depends(get_db),
) -> TestAssignResponse:
    _, actor = auth
    test = load_test_or_404(db, test_id)
    redis_client = tests_pkg.get_redis_client()

    targets: dict[uuid.UUID, User] = {}
    not_found_emails: list[str] = []

    if payload.student_ids:
        rows = (
            db.query(User)
            .filter(User.id.in_(payload.student_ids), User.role == UserRole.STUDENT)
            .all()
        )
        for u in rows:
            targets[u.id] = u

    for raw_email in payload.student_emails:
        cleaned = raw_email.strip().lower()
        if not cleaned:
            continue
        u = db.query(User).filter(User.email == cleaned, User.role == UserRole.STUDENT).first()
        if u is None:
            not_found_emails.append(cleaned)
        else:
            targets[u.id] = u

    assigned_count = 0
    already_count = 0
    for student in targets.values():
        existing = (
            db.query(TestEnrollment.id)
            .filter(TestEnrollment.test_id == test.id, TestEnrollment.student_id == student.id)
            .first()
        )
        if existing is not None:
            already_count += 1
            continue
        db.add(TestEnrollment(test_id=test.id, student_id=student.id))
        enqueue_email(
            db,
            recipient_email=student.email,
            template_type=EmailTemplateType.TEST_ASSIGNED,
            context={"full_name": student.full_name, "test_title": test.title},
            redis_client=redis_client,
        )
        assigned_count += 1

    record_audit(
        db,
        action="TEST_STUDENTS_ASSIGNED",
        actor=actor,
        target_type="test",
        target_id=str(test.id),
        metadata={"assigned_count": assigned_count, "already_enrolled": already_count},
        ip_address=get_client_ip(request),
    )
    db.commit()
    return TestAssignResponse(
        assigned_count=assigned_count,
        already_enrolled_count=already_count,
        not_found_emails=not_found_emails,
    )


@router.get(
    "/{test_id}/drafts",
    response_model=list[LiveDraftOut],
    dependencies=[Depends(require_roles(UserRole.TEACHER, UserRole.ADMIN))],
)
def list_live_drafts(test_id: uuid.UUID, db: Session = Depends(get_db)) -> list[LiveDraftOut]:
    load_test_or_404(db, test_id)
    rows = (
        db.query(CodeDraft, User.full_name, User.email, Problem.title)
        .join(User, User.id == CodeDraft.student_id)
        .join(Problem, Problem.id == CodeDraft.problem_id)
        .filter(CodeDraft.test_id == test_id)
        .order_by(CodeDraft.updated_at.desc())
        .limit(200)
        .all()
    )
    return [
        LiveDraftOut(
            student_id=draft.student_id,
            student_name=full_name,
            student_email=email,
            problem_id=draft.problem_id,
            problem_title=prob_title,
            language=draft.language,
            source_code=draft.source_code,
            updated_at=draft.updated_at,
        )
        for draft, full_name, email, prob_title in rows
    ]


@router.get(
    "/{test_id}/integrity-events",
    response_model=list[IntegrityEventOut],
    dependencies=[Depends(require_roles(UserRole.TEACHER, UserRole.ADMIN))],
)
def list_integrity_events(
    test_id: uuid.UUID,
    student_id: uuid.UUID | None = None,
    db: Session = Depends(get_db),
) -> list[IntegrityEventOut]:
    load_test_or_404(db, test_id)
    query = (
        db.query(IntegrityEvent, User.full_name, User.email)
        .join(User, User.id == IntegrityEvent.student_id)
        .filter(IntegrityEvent.test_id == test_id)
    )
    if student_id is not None:
        query = query.filter(IntegrityEvent.student_id == student_id)
    rows = query.order_by(IntegrityEvent.occurred_at.desc()).limit(500).all()
    return [
        IntegrityEventOut(
            id=ev.id,
            test_id=ev.test_id,
            student_id=ev.student_id,
            student_name=full_name,
            student_email=email,
            problem_id=ev.problem_id,
            event_type=ev.event_type,
            metadata_json=ev.metadata_json,
            occurred_at=ev.occurred_at,
        )
        for ev, full_name, email in rows
    ]


@router.get(
    "/{test_id}/submissions",
    response_model=list[StaffSubmissionSummaryOut],
    dependencies=[Depends(require_roles(UserRole.TEACHER, UserRole.ADMIN))],
)
def list_test_submissions(
    test_id: uuid.UUID, db: Session = Depends(get_db)
) -> list[StaffSubmissionSummaryOut]:
    load_test_or_404(db, test_id)
    rows = (
        db.query(Submission, User.full_name, User.email, Problem.title, AIEvaluation)
        .join(User, User.id == Submission.student_id)
        .outerjoin(Problem, Problem.id == Submission.problem_id)
        .outerjoin(AIEvaluation, AIEvaluation.submission_id == Submission.id)
        .filter(Submission.test_id == test_id)
        .order_by(Submission.created_at.desc())
        .limit(500)
        .all()
    )
    return [
        StaffSubmissionSummaryOut(
            id=sub.id,
            student_id=sub.student_id,
            student_name=full_name,
            student_email=email,
            problem_id=sub.problem_id,
            problem_title=prob_title or "Problem",
            language=sub.language,
            status=sub.status,
            verdict=sub.verdict,
            passed_count=sub.passed_count,
            total_count=sub.total_count,
            peak_time_ms=sub.peak_time_ms,
            peak_memory_kb=sub.peak_memory_kb,
            flagged_for_review=sub.flagged_for_review,
            flag_reason=sub.flag_reason,
            ai_status=ai_eval.status if ai_eval is not None else None,
            ai_assessment=ai_eval.assessment if ai_eval is not None else None,
            ai_score=ai_eval.score if ai_eval is not None else None,
            created_at=sub.created_at,
            judged_at=sub.judged_at,
        )
        for sub, full_name, email, prob_title, ai_eval in rows
    ]


@router.get(
    "/{test_id}/submissions/{submission_id}/ai-evaluation",
    response_model=AIEvaluationOut,
    dependencies=[Depends(require_roles(UserRole.TEACHER, UserRole.ADMIN))],
)
def get_submission_ai_evaluation(
    test_id: uuid.UUID,
    submission_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> AIEvaluationOut:
    load_test_or_404(db, test_id)
    sub = (
        db.query(Submission)
        .filter(Submission.id == submission_id, Submission.test_id == test_id)
        .first()
    )
    if sub is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Submission not found.")
    eval_row = db.query(AIEvaluation).filter(AIEvaluation.submission_id == sub.id).first()
    if eval_row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No AI evaluation recorded for this submission yet.",
        )
    return AIEvaluationOut(**serialize_ai_evaluation(eval_row, sub))


@router.post(
    "/{test_id}/submissions/{submission_id}/ai-retry",
    response_model=AIEvaluationOut,
    dependencies=[Depends(require_roles(UserRole.TEACHER, UserRole.ADMIN))],
)
def retry_submission_ai_evaluation(
    test_id: uuid.UUID,
    submission_id: uuid.UUID,
    request: Request,
    auth: tuple[UserSession, User] = Depends(require_csrf),
    db: Session = Depends(get_db),
) -> AIEvaluationOut:
    _, user = auth
    load_test_or_404(db, test_id)
    sub = (
        db.query(Submission)
        .filter(Submission.id == submission_id, Submission.test_id == test_id)
        .first()
    )
    if sub is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Submission not found.")
    redis_client = tests_pkg.get_redis_client()
    eval_row = enqueue_ai_judge(db, sub, redis_client=redis_client)
    if eval_row is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Submission must be FINISHED (non-IE) before running AI judge.",
        )
    record_audit(
        db,
        action="AI_JUDGE_RETRY",
        actor=user,
        target_type="submission",
        target_id=str(sub.id),
        ip_address=get_client_ip(request),
    )
    db.commit()
    db.refresh(eval_row)
    return AIEvaluationOut(**serialize_ai_evaluation(eval_row, sub))
