import pytest

from app.models.enums import ComparisonMode
from app.services.comparators import compare_outputs


def test_ignore_trailing_whitespace_mode() -> None:
    assert compare_outputs(
        "42   \nhello \n\n",
        "42\nhello",
        ComparisonMode.IGNORE_TRAILING_WHITESPACE,
    )
    assert compare_outputs(
        "1 2\r\n3 4\r\n",
        "1 2\n3 4\n",
        ComparisonMode.IGNORE_TRAILING_WHITESPACE,
    )
    assert not compare_outputs(
        "42\nworld",
        "42\nhello",
        ComparisonMode.IGNORE_TRAILING_WHITESPACE,
    )


def test_exact_mode() -> None:
    assert compare_outputs("42\n", "42\n", ComparisonMode.EXACT)
    assert not compare_outputs("42 \n", "42\n", ComparisonMode.EXACT)
    assert not compare_outputs("42\r\n", "42\n", ComparisonMode.EXACT)


def test_token_mode() -> None:
    assert compare_outputs("1   2\n3\t4", "1 2 3 4", ComparisonMode.TOKEN)
    assert not compare_outputs("1 2 3", "1 2 4", ComparisonMode.TOKEN)
    assert not compare_outputs("1 2", "1 2 3", ComparisonMode.TOKEN)


def test_float_tolerance_mode_and_non_finite_rejection() -> None:
    assert compare_outputs("3.1415927", "3.1415926", ComparisonMode.FLOAT_TOLERANCE, 1e-6)
    assert compare_outputs("1000000.5", "1000000.0", ComparisonMode.FLOAT_TOLERANCE, 1e-6)
    assert not compare_outputs("3.14", "3.15", ComparisonMode.FLOAT_TOLERANCE, 1e-6)
    # NaN and Infinity must always fail even when identical strings
    assert not compare_outputs("nan", "nan", ComparisonMode.FLOAT_TOLERANCE, 1e-6)
    assert not compare_outputs("NaN", "NaN", ComparisonMode.FLOAT_TOLERANCE, 1e-6)
    assert not compare_outputs("inf", "inf", ComparisonMode.FLOAT_TOLERANCE, 1e-6)
    assert not compare_outputs("-inf", "-inf", ComparisonMode.FLOAT_TOLERANCE, 1e-6)

    with pytest.raises(ValueError):
        compare_outputs("1.0", "1.0", ComparisonMode.FLOAT_TOLERANCE, -1e-6)
