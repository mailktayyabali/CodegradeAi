import csv
import io
import json
import posixpath
import zipfile
from dataclasses import dataclass

MAX_UPLOAD_BYTES = 5 * 1024 * 1024  # 5 MB compressed/raw upload limit
MAX_UNCOMPRESSED_ZIP_BYTES = 10 * 1024 * 1024  # 10 MB anti-zip-bomb ceiling
MAX_CASES_PER_UPLOAD = 100
MAX_CASE_TEXT_BYTES = 512 * 1024


@dataclass(frozen=True)
class ParsedTestCase:
    input_text: str
    expected_output_text: str
    is_public: bool = False
    weight: float = 1.0
    explanation: str = ""


class BulkImportError(ValueError):
    """Raised when an uploaded bulk test-case file is malformed or violates security limits."""


def _parse_bool(raw: object) -> bool:
    if isinstance(raw, bool):
        return raw
    text = str(raw or "").strip().lower()
    return text in {"1", "true", "yes", "public"}


def _parse_weight(raw: object) -> float:
    if raw is None or str(raw).strip() == "":
        return 1.0
    try:
        val = float(raw)
    except (TypeError, ValueError) as exc:
        raise BulkImportError(f"Invalid weight value: {raw!r}") from exc
    if val <= 0 or val > 1000:
        raise BulkImportError(f"Weight must be > 0 and <= 1000 (got {val}).")
    return val


def _validate_case(case: ParsedTestCase, index: int) -> ParsedTestCase:
    if len(case.input_text.encode("utf-8")) > MAX_CASE_TEXT_BYTES:
        raise BulkImportError(f"Test case #{index} input exceeds 512 KB limit.")
    if len(case.expected_output_text.encode("utf-8")) > MAX_CASE_TEXT_BYTES:
        raise BulkImportError(f"Test case #{index} expected output exceeds 512 KB limit.")
    return case


def _parse_json_cases(raw_bytes: bytes) -> list[ParsedTestCase]:
    try:
        payload = json.loads(raw_bytes.decode("utf-8-sig"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise BulkImportError("Invalid UTF-8 JSON file.") from exc

    if isinstance(payload, dict) and "test_cases" in payload:
        items = payload["test_cases"]
    elif isinstance(payload, list):
        items = payload
    else:
        raise BulkImportError("JSON must be an array of test cases or {'test_cases': [...]}.")

    if not isinstance(items, list) or not items:
        raise BulkImportError("JSON contains no test cases.")
    if len(items) > MAX_CASES_PER_UPLOAD:
        raise BulkImportError(f"Maximum {MAX_CASES_PER_UPLOAD} test cases per upload.")

    parsed: list[ParsedTestCase] = []
    for idx, item in enumerate(items, start=1):
        if not isinstance(item, dict):
            raise BulkImportError(f"Entry #{idx} must be a JSON object.")
        inp = item.get("input", item.get("input_text"))
        out = item.get("expected_output", item.get("expected_output_text"))
        if inp is None or out is None:
            raise BulkImportError(f"Entry #{idx} must include 'input' and 'expected_output'.")
        parsed.append(
            _validate_case(
                ParsedTestCase(
                    input_text=str(inp),
                    expected_output_text=str(out),
                    is_public=_parse_bool(item.get("is_public", False)),
                    weight=_parse_weight(item.get("weight", 1.0)),
                    explanation=str(item.get("explanation") or "")[:4000],
                ),
                idx,
            )
        )
    return parsed


def _parse_csv_cases(raw_bytes: bytes) -> list[ParsedTestCase]:
    try:
        text = raw_bytes.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise BulkImportError("CSV file must be UTF-8 encoded.") from exc

    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames:
        raise BulkImportError("CSV file is empty or missing headers.")

    headers = {h.strip().lower(): h for h in reader.fieldnames if h}
    in_col = headers.get("input") or headers.get("input_text")
    out_col = headers.get("expected_output") or headers.get("expected_output_text")
    if not in_col or not out_col:
        raise BulkImportError("CSV header must include 'input' and 'expected_output'.")

    pub_col = headers.get("is_public")
    weight_col = headers.get("weight")
    exp_col = headers.get("explanation")

    parsed: list[ParsedTestCase] = []
    for idx, row in enumerate(reader, start=1):
        if idx > MAX_CASES_PER_UPLOAD:
            raise BulkImportError(f"Maximum {MAX_CASES_PER_UPLOAD} test cases per upload.")
        inp = row.get(in_col)
        out = row.get(out_col)
        if inp is None or out is None:
            raise BulkImportError(f"CSV row {idx + 1} is missing input or expected_output.")
        parsed.append(
            _validate_case(
                ParsedTestCase(
                    input_text=inp,
                    expected_output_text=out,
                    is_public=_parse_bool(row.get(pub_col)) if pub_col else False,
                    weight=_parse_weight(row.get(weight_col)) if weight_col else 1.0,
                    explanation=(row.get(exp_col) or "")[:4000] if exp_col else "",
                ),
                idx,
            )
        )

    if not parsed:
        raise BulkImportError("CSV contains no test case rows.")
    return parsed


def _normalize_zip_member(name: str) -> str:
    clean = name.replace("\\", "/")
    if clean.startswith("/") or ".." in clean.split("/"):
        raise BulkImportError(f"Unsafe path in ZIP archive: {name!r}")
    normalized = posixpath.normpath(clean)
    if normalized.startswith("..") or normalized.startswith("/"):
        raise BulkImportError(f"Unsafe path in ZIP archive: {name!r}")
    return normalized


def _parse_zip_cases(raw_bytes: bytes) -> list[ParsedTestCase]:
    try:
        zf = zipfile.ZipFile(io.BytesIO(raw_bytes))
    except zipfile.BadZipFile as exc:
        raise BulkImportError("Uploaded file is not a valid ZIP archive.") from exc

    with zf:
        infos = [info for info in zf.infolist() if not info.is_dir()]
        total_uncompressed = sum(info.file_size for info in infos)
        if total_uncompressed > MAX_UNCOMPRESSED_ZIP_BYTES:
            raise BulkImportError("ZIP uncompressed size exceeds 10 MB security limit.")

        inputs: dict[str, tuple[str, bool]] = {}
        outputs: dict[str, str] = {}

        for info in infos:
            # Reject symlinks (Unix mode 0o120000 in upper 16 bits of external_attr)
            if (info.external_attr >> 16) & 0o170000 == 0o120000:
                raise BulkImportError("Symbolic links are not allowed in ZIP uploads.")
            norm = _normalize_zip_member(info.filename)
            if norm.startswith("__MACOSX/") or posixpath.basename(norm).startswith("."):
                continue

            parts = norm.split("/")
            base = parts[-1]
            lower_norm = norm.lower()
            is_public = any(
                p.lower().startswith(("public", "sample")) for p in parts
            )

            try:
                content = zf.read(info).decode("utf-8")
            except UnicodeDecodeError as exc:
                raise BulkImportError(f"ZIP entry {norm!r} must be UTF-8 text.") from exc

            if base.lower().endswith(".in"):
                key = norm[:-3]
                inputs[key] = (content, is_public)
            elif base.lower().endswith(".out") or base.lower().endswith(".ans"):
                key = norm.rsplit(".", 1)[0]
                outputs[key] = content
            elif len(parts) >= 2 and parts[-2].lower() in {"in", "input", "inputs"}:
                stem = base.rsplit(".", 1)[0]
                prefix = "/".join(parts[:-2])
                key = f"{prefix}/{stem}" if prefix else stem
                inputs[key] = (content, is_public)
            elif len(parts) >= 2 and parts[-2].lower() in {"out", "output", "outputs"}:
                stem = base.rsplit(".", 1)[0]
                prefix = "/".join(parts[:-2])
                key = f"{prefix}/{stem}" if prefix else stem
                outputs[key] = content
            elif lower_norm.endswith(".json") and len(infos) == 1:
                return _parse_json_cases(content.encode("utf-8"))

        paired_keys = sorted(set(inputs.keys()) & set(outputs.keys()))
        if not paired_keys:
            raise BulkImportError(
                "No paired input/output files found in ZIP. Use <name>.in + <name>.out or in/<name>.txt + out/<name>.txt."
            )
        if len(paired_keys) > MAX_CASES_PER_UPLOAD:
            raise BulkImportError(f"Maximum {MAX_CASES_PER_UPLOAD} test cases per upload.")

        parsed: list[ParsedTestCase] = []
        for idx, key in enumerate(paired_keys, start=1):
            inp_text, is_pub = inputs[key]
            parsed.append(
                _validate_case(
                    ParsedTestCase(
                        input_text=inp_text,
                        expected_output_text=outputs[key],
                        is_public=is_pub,
                        weight=1.0,
                    ),
                    idx,
                )
            )
        return parsed


def parse_bulk_test_cases(filename: str, raw_bytes: bytes) -> list[ParsedTestCase]:
    """Parse and security-validate bulk test cases from ZIP, JSON, or CSV bytes."""
    if not raw_bytes:
        raise BulkImportError("Uploaded file is empty.")
    if len(raw_bytes) > MAX_UPLOAD_BYTES:
        raise BulkImportError("Upload exceeds 5 MB limit.")

    lower_name = (filename or "").lower()
    if lower_name.endswith(".json"):
        return _parse_json_cases(raw_bytes)
    if lower_name.endswith(".csv"):
        return _parse_csv_cases(raw_bytes)
    if lower_name.endswith(".zip"):
        return _parse_zip_cases(raw_bytes)
    raise BulkImportError("Unsupported file format. Upload a .zip, .json, or .csv file.")
