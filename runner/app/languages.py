from dataclasses import dataclass

from app.schemas import LanguageKey


@dataclass(frozen=True)
class LanguageSpec:
    key: LanguageKey
    image: str
    compiled: bool
    pids_limit: int
    memory_overhead_mb: int = 0


LANGUAGE_SPECS: dict[LanguageKey, LanguageSpec] = {
    "python": LanguageSpec(
        key="python",
        image="codegrade-lang-python:latest",
        compiled=False,
        pids_limit=32,
    ),
    "c": LanguageSpec(
        key="c",
        image="codegrade-lang-cpp:latest",
        compiled=True,
        pids_limit=32,
    ),
    "cpp": LanguageSpec(
        key="cpp",
        image="codegrade-lang-cpp:latest",
        compiled=True,
        pids_limit=32,
    ),
    "java": LanguageSpec(
        key="java",
        image="codegrade-lang-java:latest",
        compiled=True,
        pids_limit=64,
        memory_overhead_mb=128,
    ),
    "javascript": LanguageSpec(
        key="javascript",
        image="codegrade-lang-javascript:latest",
        compiled=False,
        pids_limit=64,
    ),
}

SUPPORTED_LANGUAGES: list[str] = list(LANGUAGE_SPECS.keys())
