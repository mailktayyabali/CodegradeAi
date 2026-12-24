import io
import json
import zipfile

import pytest

from app.services.testcase_import import BulkImportError, parse_bulk_test_cases


def _make_zip(entries: dict[str, bytes], *, symlink_name: str | None = None) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for name, data in entries.items():
            zf.writestr(name, data)
        if symlink_name:
            zi = zipfile.ZipInfo(symlink_name)
            zi.external_attr = (0o120777 << 16)
            zf.writestr(zi, b"/etc/passwd")
    return buf.getvalue()


def test_parse_json_and_csv_bulk_cases() -> None:
    json_payload = json.dumps(
        [
            {"input": "1 2\n", "expected_output": "3\n", "is_public": True, "weight": 2.0},
            {"input": "10 20\n", "expected_output": "30\n", "is_public": False, "weight": 5.0},
        ]
    ).encode("utf-8")
    cases = parse_bulk_test_cases("cases.json", json_payload)
    assert len(cases) == 2
    assert cases[0].is_public is True
    assert cases[0].weight == 2.0
    assert cases[1].is_public is False

    csv_payload = (
        b"input,expected_output,is_public,weight,explanation\n"
        b"2 2,4,true,1.5,Sample\n"
        b"5 6,11,false,3,\n"
    )
    csv_cases = parse_bulk_test_cases("cases.csv", csv_payload)
    assert len(csv_cases) == 2
    assert csv_cases[0].explanation == "Sample"
    assert csv_cases[1].weight == 3.0


def test_parse_zip_paired_formats() -> None:
    raw = _make_zip(
        {
            "public/01.in": b"1 2\n",
            "public/01.out": b"3\n",
            "hidden/in/02.txt": b"4 5\n",
            "hidden/out/02.txt": b"9\n",
        }
    )
    cases = parse_bulk_test_cases("suite.zip", raw)
    assert len(cases) == 2
    by_in = {c.input_text: c for c in cases}
    assert by_in["1 2\n"].is_public is True
    assert by_in["4 5\n"].is_public is False


def test_zip_security_blocks_traversal_symlink_and_bomb() -> None:
    # Zip Slip traversal
    traversal_zip = _make_zip({"../evil.in": b"1", "../evil.out": b"1"})
    with pytest.raises(BulkImportError, match="Unsafe path"):
        parse_bulk_test_cases("evil.zip", traversal_zip)

    # Symlink entry
    symlink_zip = _make_zip({"1.in": b"1", "1.out": b"1"}, symlink_name="link.in")
    with pytest.raises(BulkImportError, match="Symbolic links"):
        parse_bulk_test_cases("sym.zip", symlink_zip)

    # Decompression bomb (>10 MB uncompressed)
    bomb_zip = _make_zip({"big.in": b"A" * (11 * 1024 * 1024), "big.out": b"1"})
    with pytest.raises(BulkImportError, match="10 MB"):
        parse_bulk_test_cases("bomb.zip", bomb_zip)

    # Unsupported extension
    with pytest.raises(BulkImportError, match="Unsupported"):
        parse_bulk_test_cases("cases.exe", b"abc")
