"""Suggest existing test paths based on changed and impacted files."""

from pathlib import PurePosixPath


def suggest_tests(paths: list[str], available_paths: list[str]) -> list[str]:
    """Match conventional test filenames against source file stems."""
    stems = {PurePosixPath(path).stem.lower() for path in paths}
    suggestions = set()
    for path in available_paths:
        candidate = PurePosixPath(path)
        stem = candidate.stem.lower()
        is_test = (
            any(part.lower() in {"test", "tests", "__tests__", "spec"} for part in candidate.parts[:-1])
            or stem.startswith("test_") or stem.endswith(("_test", ".test", ".spec"))
        )
        normalized = stem.removeprefix("test_").removesuffix("_test").removesuffix(".test").removesuffix(".spec")
        if is_test and normalized in stems:
            suggestions.add(path)
    return sorted(suggestions)
