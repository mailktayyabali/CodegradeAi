from app.models.enums import ComparisonMode, Verdict
from app.services.verdict_service import (
    CaseSpec,
    evaluate_execution_response,
    redact_stderr_for_student,
)


def test_evaluate_ac_and_wa_with_stop_on_first_fail() -> None:
    cases = [
        CaseSpec(case_id="c1", stdin="1", expected_output="1\n", is_public=True),
        CaseSpec(case_id="c2", stdin="2", expected_output="4\n", is_public=False),
        CaseSpec(case_id="c3", stdin="3", expected_output="9\n", is_public=False),
    ]
    raw_ok = {
        "compile_status": "OK",
        "results": [
            {"case_id": "c1", "status": "OK", "stdout": "1\n", "time_ms": 12, "memory_kb": 100},
            {"case_id": "c2", "status": "OK", "stdout": "4\n", "time_ms": 20, "memory_kb": 200},
            {"case_id": "c3", "status": "OK", "stdout": "9\n", "time_ms": 15, "memory_kb": 150},
        ],
    }
    res = evaluate_execution_response(raw_ok, cases)
    assert res.overall_verdict == Verdict.AC
    assert res.passed_count == 3
    assert res.total_count == 3
    assert res.peak_time_ms == 20
    assert res.peak_memory_kb == 200

    raw_wa = {
        "compile_status": "OK",
        "results": [
            {"case_id": "c1", "status": "OK", "stdout": "1\n", "time_ms": 10, "memory_kb": 100},
            {"case_id": "c2", "status": "OK", "stdout": "5\n", "time_ms": 10, "memory_kb": 100},
            {"case_id": "c3", "status": "OK", "stdout": "9\n", "time_ms": 10, "memory_kb": 100},
        ],
    }
    res_stop = evaluate_execution_response(raw_wa, cases, stop_on_first_fail=True)
    assert res_stop.overall_verdict == Verdict.WA
    assert res_stop.passed_count == 1
    assert len(res_stop.case_results) == 2

    res_all = evaluate_execution_response(
        raw_wa, cases, comparison_mode=ComparisonMode.TOKEN, stop_on_first_fail=False
    )
    assert res_all.overall_verdict == Verdict.WA
    assert res_all.passed_count == 2
    assert len(res_all.case_results) == 3


def test_evaluate_ce_ie_and_runtime_verdicts() -> None:
    cases = [CaseSpec(case_id="c1", stdin="", expected_output="ok")]
    ce = evaluate_execution_response(
        {"compile_status": "CE", "compile_output": "syntax error", "results": []},
        cases,
    )
    assert ce.overall_verdict == Verdict.CE
    assert ce.compile_output == "syntax error"

    ie = evaluate_execution_response(
        {"compile_status": "IE", "compile_output": "down", "results": []},
        cases,
    )
    assert ie.overall_verdict == Verdict.IE

    for status_str, expected_verdict in [
        ("RE", Verdict.RE),
        ("TLE", Verdict.TLE),
        ("MLE", Verdict.MLE),
        ("OLE", Verdict.OLE),
    ]:
        res = evaluate_execution_response(
            {"compile_status": "OK", "results": [{"case_id": "c1", "status": status_str}]},
            cases,
        )
        assert res.overall_verdict == expected_verdict


def test_redact_stderr_prevents_hidden_test_leak() -> None:
    secret_err = "ValueError: invalid literal for int() with base 10: 'SECRET_HIDDEN_SENTINEL_99182'"
    hidden_out = redact_stderr_for_student(secret_err, is_public=False, verdict=Verdict.RE)
    assert "SECRET_HIDDEN_SENTINEL_99182" not in hidden_out
    assert hidden_out == "Runtime error on hidden test case."

    public_out = redact_stderr_for_student(secret_err, is_public=True, verdict=Verdict.RE)
    assert "SECRET_HIDDEN_SENTINEL_99182" in public_out
