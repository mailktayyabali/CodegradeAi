import math

from app.models.enums import ComparisonMode


def _normalize_ignore_trailing_ws(text: str) -> str:
    """Normalize line endings, strip per-line trailing spaces, and drop trailing blank lines."""
    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    lines = [line.rstrip() for line in normalized.split("\n")]
    while lines and lines[-1] == "":
        lines.pop()
    return "\n".join(lines)


def _compare_float_tokens(actual: str, expected: str, tolerance: float) -> bool:
    """Compare outputs token-by-token allowing numeric tolerance while rejecting NaN/Inf."""
    if not math.isfinite(tolerance) or tolerance < 0:
        raise ValueError("Float tolerance must be a finite non-negative number.")

    actual_tokens = actual.split()
    expected_tokens = expected.split()
    if len(actual_tokens) != len(expected_tokens):
        return False

    for a_tok, e_tok in zip(actual_tokens, expected_tokens, strict=True):
        if a_tok == e_tok:
            # Reject literal NaN/Inf matches even if both tokens match textually.
            try:
                val = float(e_tok)
                if not math.isfinite(val):
                    return False
            except ValueError:
                pass
            continue

        try:
            a_val = float(a_tok)
            e_val = float(e_tok)
        except ValueError:
            return False

        if not (math.isfinite(a_val) and math.isfinite(e_val)):
            return False

        if abs(a_val - e_val) > tolerance * max(1.0, abs(e_val)):
            return False

    return True


def compare_outputs(
    actual: str,
    expected: str,
    mode: ComparisonMode = ComparisonMode.IGNORE_TRAILING_WHITESPACE,
    float_tolerance: float = 1e-6,
) -> bool:
    """Compare student stdout against expected output outside the sandbox."""
    if mode == ComparisonMode.EXACT:
        return actual == expected
    if mode == ComparisonMode.IGNORE_TRAILING_WHITESPACE:
        return _normalize_ignore_trailing_ws(actual) == _normalize_ignore_trailing_ws(expected)
    if mode == ComparisonMode.TOKEN:
        return actual.split() == expected.split()
    if mode == ComparisonMode.FLOAT_TOLERANCE:
        return _compare_float_tokens(actual, expected, float_tolerance)
    raise ValueError(f"Unsupported comparison mode: {mode}")
