import uuid

from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.api.deps import get_client_ip, require_csrf, require_roles
from app.api.problems.helpers import load_problem_or_404
from app.db.base import utcnow
from app.db.session import get_db
from app.models.enums import UserRole
from app.models.problem import ProblemStarterCode, TestCase
from app.models.user import User, UserSession
from app.schemas.auth import MessageResponse
from app.schemas.problem import (
    BulkTestCaseImportResponse,
    StaffTestCaseOut,
    StarterCodeOut,
    StarterCodeUpsert,
    TestCaseCreate,
    TestCaseUpdate,
)
from app.services.audit_service import record_audit
from app.services.problem_service import (
    ProblemRuleError,
    invalidate_reference_verification,
    validate_enabled_language,
)
from app.services.testcase_import import (
    MAX_UPLOAD_BYTES,
    BulkImportError,
    parse_bulk_test_cases,
)

router = APIRouter()


@router.put(
    "/api/problems/{problem_id}/starter-codes",
    response_model=StarterCodeOut,
    dependencies=[Depends(require_roles(UserRole.TEACHER))],
)
def upsert_starter_code(
    problem_id: uuid.UUID,
    payload: StarterCodeUpsert,
    _auth: tuple[UserSession, User] = Depends(require_csrf),
    db: Session = Depends(get_db),
) -> StarterCodeOut:
    """Create or replace starter code for an enabled language."""
    problem = load_problem_or_404(db, problem_id)
    try:
        lang = validate_enabled_language(db, payload.language)
    except ProblemRuleError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
        ) from exc

    row = (
        db.query(ProblemStarterCode)
        .filter(ProblemStarterCode.problem_id == problem.id, ProblemStarterCode.language == lang)
        .first()
    )
    if row is None:
        row = ProblemStarterCode(problem_id=problem.id, language=lang, code=payload.code)
        db.add(row)
    else:
        row.code = payload.code

    problem.updated_at = utcnow()
    db.commit()
    db.refresh(row)
    return StarterCodeOut.model_validate(row)


@router.delete(
    "/api/problems/{problem_id}/starter-codes/{language}",
    response_model=MessageResponse,
    dependencies=[Depends(require_roles(UserRole.TEACHER))],
)
def delete_starter_code(
    problem_id: uuid.UUID,
    language: str,
    _auth: tuple[UserSession, User] = Depends(require_csrf),
    db: Session = Depends(get_db),
) -> MessageResponse:
    """Remove starter code for a language."""
    problem = load_problem_or_404(db, problem_id)
    lang = language.strip().lower()
    row = (
        db.query(ProblemStarterCode)
        .filter(ProblemStarterCode.problem_id == problem.id, ProblemStarterCode.language == lang)
        .first()
    )
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Starter code not found.")
    db.delete(row)
    problem.updated_at = utcnow()
    db.commit()
    return MessageResponse(message=f"Removed starter code for {lang}.")


@router.post(
    "/api/problems/{problem_id}/test-cases",
    response_model=StaffTestCaseOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_roles(UserRole.TEACHER))],
)
def add_test_case(
    problem_id: uuid.UUID,
    payload: TestCaseCreate,
    _auth: tuple[UserSession, User] = Depends(require_csrf),
    db: Session = Depends(get_db),
) -> StaffTestCaseOut:
    """Add a single public or hidden test case (invalidates prior verification)."""
    problem = load_problem_or_404(db, problem_id)
    max_ord = (
        db.query(func.max(TestCase.ordinal)).filter(TestCase.problem_id == problem.id).scalar() or 0
    )
    tc = TestCase(
        problem_id=problem.id,
        ordinal=payload.ordinal or (int(max_ord) + 1),
        is_public=payload.is_public,
        weight=payload.weight,
        input_text=payload.input_text,
        expected_output_text=payload.expected_output_text,
        explanation=payload.explanation,
    )
    db.add(tc)
    invalidate_reference_verification(problem)
    problem.updated_at = utcnow()
    db.commit()
    db.refresh(tc)
    return StaffTestCaseOut.model_validate(tc)


@router.patch(
    "/api/problems/{problem_id}/test-cases/{case_id}",
    response_model=StaffTestCaseOut,
    dependencies=[Depends(require_roles(UserRole.TEACHER))],
)
def update_test_case(
    problem_id: uuid.UUID,
    case_id: uuid.UUID,
    payload: TestCaseUpdate,
    _auth: tuple[UserSession, User] = Depends(require_csrf),
    db: Session = Depends(get_db),
) -> StaffTestCaseOut:
    """Update a test case (invalidates prior reference verification)."""
    problem = load_problem_or_404(db, problem_id)
    tc = (
        db.query(TestCase)
        .filter(TestCase.id == case_id, TestCase.problem_id == problem.id)
        .first()
    )
    if tc is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Test case not found.")

    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(tc, field, value)

    invalidate_reference_verification(problem)
    problem.updated_at = utcnow()
    db.commit()
    db.refresh(tc)
    return StaffTestCaseOut.model_validate(tc)


@router.delete(
    "/api/problems/{problem_id}/test-cases/{case_id}",
    response_model=MessageResponse,
    dependencies=[Depends(require_roles(UserRole.TEACHER))],
)
def delete_test_case(
    problem_id: uuid.UUID,
    case_id: uuid.UUID,
    _auth: tuple[UserSession, User] = Depends(require_csrf),
    db: Session = Depends(get_db),
) -> MessageResponse:
    """Delete a test case (invalidates prior reference verification)."""
    problem = load_problem_or_404(db, problem_id)
    tc = (
        db.query(TestCase)
        .filter(TestCase.id == case_id, TestCase.problem_id == problem.id)
        .first()
    )
    if tc is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Test case not found.")

    db.delete(tc)
    invalidate_reference_verification(problem)
    problem.updated_at = utcnow()
    db.commit()
    return MessageResponse(message="Test case deleted.")


@router.post(
    "/api/problems/{problem_id}/test-cases/bulk",
    response_model=BulkTestCaseImportResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_roles(UserRole.TEACHER))],
)
async def bulk_upload_test_cases(
    problem_id: uuid.UUID,
    request: Request,
    file: UploadFile = File(...),
    auth: tuple[UserSession, User] = Depends(require_csrf),
    db: Session = Depends(get_db),
) -> BulkTestCaseImportResponse:
    """Bulk upload test cases from ZIP, JSON, or CSV with bounded read & security checks."""
    _, actor = auth
    problem = load_problem_or_404(db, problem_id)
    raw_bytes = await file.read(MAX_UPLOAD_BYTES + 1)

    try:
        parsed = parse_bulk_test_cases(file.filename or "", raw_bytes)
    except BulkImportError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    max_ord = (
        db.query(func.max(TestCase.ordinal)).filter(TestCase.problem_id == problem.id).scalar() or 0
    )
    public_added = 0
    hidden_added = 0
    for offset, item in enumerate(parsed, start=1):
        db.add(
            TestCase(
                problem_id=problem.id,
                ordinal=int(max_ord) + offset,
                is_public=item.is_public,
                weight=item.weight,
                input_text=item.input_text,
                expected_output_text=item.expected_output_text,
                explanation=item.explanation,
            )
        )
        if item.is_public:
            public_added += 1
        else:
            hidden_added += 1

    invalidate_reference_verification(problem)
    problem.updated_at = utcnow()
    record_audit(
        db,
        action="TEST_CASES_BULK_IMPORTED",
        actor=actor,
        target_type="problem",
        target_id=str(problem.id),
        metadata={
            "filename": (file.filename or "")[:120],
            "imported_count": len(parsed),
            "public_count": public_added,
            "hidden_count": hidden_added,
        },
        ip_address=get_client_ip(request),
    )
    db.commit()
    return BulkTestCaseImportResponse(
        imported_count=len(parsed),
        public_count=public_added,
        hidden_count=hidden_added,
    )
