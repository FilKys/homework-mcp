from __future__ import annotations

import re
from collections.abc import Iterator
from pathlib import Path
from typing import Any

SEARCH_LIMIT = 20
OPEN_QUESTION_MARKER = "[NEEDS CLARIFICATION]"
_MARKER_PREFIX = "[NEEDS CLARIFICATION"
DOC_KINDS: tuple[str, ...] = (
    "spec",
    "plan",
    "tasks",
    "contract",
    "checklist",
    "constitution",
    "open_questions",
)
MAX_FILE_BYTES = 2 * 1024 * 1024

_BASE_KINDS: tuple[str, ...] = DOC_KINDS[:-1]
_ROOT_KINDS: tuple[str, ...] = ("spec", "plan", "tasks")
_GLOB_KINDS: dict[str, str] = {"contract": "contracts", "checklist": "checklists"}
_FEATURE_RE = re.compile(r"^\d{1,6}(-[\w-]+)?$")
_NUMBER_RE = re.compile(r"^\d{1,6}$")
_HEADING_RE = re.compile(r"^#{1,6}\s+(.*)$")
_FS_ERRORS = (ValueError, OSError)
_FRAGMENT_LIMIT = 300


def _hit(
    feature: str,
    path: str,
    heading: str,
    line: int,
    fragment: str,
    kind: str,
    open_question: bool,
) -> dict[str, Any]:
    return {
        "feature": feature,
        "path": path,
        "heading": heading,
        "line": line,
        "fragment": fragment,
        "kind": kind,
        "open_question": open_question,
    }


def _answer(
    project_name: str, query: str | None, kind: str | None, hits: list[dict[str, Any]]
) -> dict[str, Any]:
    truncated = len(hits) > SEARCH_LIMIT
    return {
        "project": project_name,
        "query": query,
        "kind": kind,
        "hits": hits[:SEARCH_LIMIT],
        "limit": SEARCH_LIMIT,
        "truncated": truncated,
    }


def _inside_project(project: Path, candidate: Path) -> bool:
    try:
        return candidate.resolve().is_relative_to(project)
    except _FS_ERRORS:
        return False


def _specs_dir(project: Path) -> Path | None:
    try:
        specs = (project / "specs").resolve()
    except _FS_ERRORS:
        return None
    if not specs.is_relative_to(project) or not specs.is_dir():
        return None
    return specs


def _feature_names(project: Path) -> list[str]:
    specs = _specs_dir(project)
    if specs is None:
        return []
    try:
        return sorted(
            child.name for child in specs.iterdir() if _FEATURE_RE.match(child.name)
        )
    except _FS_ERRORS:
        return []


def _resolve_dir(project: Path, path: Path) -> Path | None:
    try:
        resolved = path.resolve()
    except _FS_ERRORS:
        return None
    if not resolved.is_relative_to(project) or not resolved.is_dir():
        return None
    return resolved


def _dedup(dirs: list[Path]) -> list[Path]:
    seen: set[Path] = set()
    unique: list[Path] = []
    for directory in dirs:
        if directory not in seen:
            seen.add(directory)
            unique.append(directory)
    return unique


def _feature_dirs(project: Path, token: str) -> list[Path]:
    """Feature directories for a reference token: full name or bare number."""
    specs = _specs_dir(project)
    if specs is None:
        return []
    if _NUMBER_RE.match(token):
        names = [
            name
            for name in _feature_names(project)
            if name == token or name.startswith(f"{token}-")
        ]
    else:
        names = [token]
    dirs = [_resolve_dir(project, specs / name) for name in names]
    return _dedup([directory for directory in dirs if directory is not None])


def _all_feature_dirs(project: Path) -> list[Path]:
    specs = _specs_dir(project)
    if specs is None:
        return []
    dirs = [_resolve_dir(project, specs / name) for name in _feature_names(project)]
    return _dedup([directory for directory in dirs if directory is not None])


def _glob_kind_docs(project: Path, directory: Path) -> list[Path]:
    """Regular .md files of a contracts/checklists subtree, sorted."""
    resolved = _resolve_dir(project, directory)
    if resolved is None:
        return []
    try:
        candidates = sorted(resolved.rglob("*.md"))
    except _FS_ERRORS:
        return []
    docs: list[Path] = []
    for path in candidates:
        try:
            doc = path.resolve()
        except _FS_ERRORS:
            continue
        if doc.is_relative_to(project) and doc.is_file():
            docs.append(doc)
    return docs


def _documents(
    project: Path, token: str | None, kind_filter: str | None
) -> Iterator[tuple[str, str, Path]]:
    """(kind, feature label, path) in final hit order: kind, path, line."""
    roots = _all_feature_dirs(project) if token is None else _feature_dirs(project, token)
    for kind in _ROOT_KINDS:
        if kind_filter is not None and kind != kind_filter:
            continue
        for root in roots:
            yield kind, root.name, root / f"{kind}.md"
    for kind, subdir in _GLOB_KINDS.items():
        if kind_filter is not None and kind != kind_filter:
            continue
        for root in roots:
            for path in _glob_kind_docs(project, root / subdir):
                yield kind, root.name, path
    if token is None and (kind_filter is None or kind_filter == "constitution"):
        yield "constitution", "", project / ".specify" / "memory" / "constitution.md"


def _openable(project: Path, path: Path) -> Path | None:
    """The resolved path if it is a regular .md-sized file inside the project."""
    try:
        resolved = path.resolve()
        if not resolved.is_relative_to(project) or not resolved.is_file():
            return None
        if resolved.stat().st_size > MAX_FILE_BYTES:
            return None
    except _FS_ERRORS:
        return None
    return resolved


def _first_word_pos(text: str, words: tuple[str, ...]) -> int:
    lowered = text.lower()
    positions = [lowered.find(word.lower()) for word in words]
    found = [position for position in positions if position >= 0]
    return min(found) if found else -1


def _fragment(line: str, words: tuple[str, ...], marker_only: bool) -> str:
    text = line.strip()
    if len(text) <= _FRAGMENT_LIMIT:
        return text
    position = text.find(_MARKER_PREFIX) if marker_only else _first_word_pos(text, words)
    if position < 0:
        return text[:_FRAGMENT_LIMIT]
    return text[position : position + _FRAGMENT_LIMIT]


def _matches(text: str, words: tuple[str, ...]) -> bool:
    lowered = text.lower()
    return all(word.lower() in lowered for word in words)


def _scan_file(
    project: Path,
    path: Path,
    kind: str,
    label: str,
    words: tuple[str, ...],
    marker_only: bool,
    budget: int,
) -> list[dict[str, Any]]:
    resolved = _openable(project, path)
    if resolved is None:
        return []
    try:
        rel_path = resolved.relative_to(project).as_posix()
    except _FS_ERRORS:
        return []
    hits: list[dict[str, Any]] = []
    heading = ""
    try:
        with resolved.open(encoding="utf-8-sig", errors="replace") as handle:
            for number, line in enumerate(handle, start=1):
                heading_match = _HEADING_RE.match(line)
                if heading_match:
                    heading = heading_match.group(1).strip()[:_FRAGMENT_LIMIT]
                if not _matches(line, words):
                    continue
                if marker_only and _MARKER_PREFIX not in line:
                    continue
                hits.append(
                    _hit(
                        label,
                        rel_path,
                        heading,
                        number,
                        _fragment(line, words, marker_only),
                        kind,
                        _MARKER_PREFIX in line,
                    )
                )
                if len(hits) >= budget:
                    break
    except _FS_ERRORS:
        pass
    return hits


def _collect(
    project: Path,
    documents: Iterator[tuple[str, str, Path]],
    words: tuple[str, ...],
    marker_only: bool,
) -> list[dict[str, Any]]:
    cap = SEARCH_LIMIT + 1
    hits: list[dict[str, Any]] = []
    for kind, label, path in documents:
        if len(hits) >= cap:
            break
        hits.extend(
            _scan_file(project, path, kind, label, words, marker_only, cap - len(hits))
        )
    return hits


def _reference_hits(
    project: Path, documents: Iterator[tuple[str, str, Path]]
) -> list[dict[str, Any]]:
    """One hit per document: line 1 only; empty files yield no hit."""
    cap = SEARCH_LIMIT + 1
    hits: list[dict[str, Any]] = []
    for kind, label, path in documents:
        if len(hits) >= cap:
            break
        resolved = _openable(project, path)
        if resolved is None:
            continue
        rel_path: str
        first: str
        try:
            rel_path = resolved.relative_to(project).as_posix()
            with resolved.open(encoding="utf-8-sig", errors="replace") as handle:
                first = handle.readline()
        except _FS_ERRORS:
            continue
        if not first:
            continue
        heading_match = _HEADING_RE.match(first)
        heading = heading_match.group(1).strip()[:_FRAGMENT_LIMIT] if heading_match else ""
        hits.append(
            _hit(
                label,
                rel_path,
                heading,
                1,
                first.strip()[:_FRAGMENT_LIMIT],
                kind,
                _MARKER_PREFIX in first,
            )
        )
    return hits


def search_payload(
    query: str | None, kind: str | None, project_path: Path, project_name: str
) -> dict[str, Any]:
    """Search Spec Kit documents of an already resolved project."""
    if kind is not None and kind not in DOC_KINDS:
        return {"error": "unknown_kind", "kinds": list(DOC_KINDS)}
    try:
        project = project_path.resolve()
    except _FS_ERRORS:
        project = project_path

    tokens = tuple(query.split()) if query else ()
    if not tokens:
        if kind == "open_questions":
            return _answer(
                project_name,
                query,
                kind,
                _collect(project, _documents(project, None, "spec"), (), True),
            )
        return {"error": "empty_query", "message": "нужна строка поиска"}

    token: str | None = None
    words = tokens
    if _FEATURE_RE.match(tokens[0]) and _feature_dirs(project, tokens[0]):
        token = tokens[0]
        words = tokens[1:]
        if not words:
            if kind == "open_questions":
                return _answer(
                    project_name,
                    query,
                    kind,
                    _collect(project, _documents(project, token, "spec"), (), True),
                )
            return _answer(
                project_name,
                query,
                kind,
                _reference_hits(project, _documents(project, token, kind)),
            )

    if kind == "open_questions":
        hits = _collect(project, _documents(project, token, "spec"), words, True)
    else:
        hits = _collect(project, _documents(project, token, kind), words, False)
    return _answer(project_name, query, kind, hits)
