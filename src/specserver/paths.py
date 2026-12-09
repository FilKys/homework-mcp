from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from pathlib import Path

PROJECT_MARKERS: tuple[str, ...] = ("specs", ".specify")

_FS_ERRORS = (ValueError, OSError)


class Outcome(Enum):
    SELECTED = "selected"
    AMBIGUOUS = "ambiguous"
    NO_PROJECTS = "no_projects"
    NOT_A_PROJECT = "not_a_project"
    OUTSIDE_ROOT = "outside_root"


@dataclass(frozen=True)
class ProjectResolution:
    outcome: Outcome
    path: Path | None = None
    candidates: tuple[str, ...] = ()


def _inside_root(resolved: Path, resolved_root: Path) -> bool:
    try:
        resolved.relative_to(resolved_root)
    except ValueError:
        return False
    return True


def _is_project(directory: Path, resolved_root: Path) -> bool:
    """Marker check that never follows symlinks escaping the root."""
    for marker in PROJECT_MARKERS:
        try:
            marker_resolved = (directory / marker).resolve()
            if not _inside_root(marker_resolved, resolved_root):
                continue
            if marker_resolved.is_dir():
                return True
        except _FS_ERRORS:
            continue
    return False


def _contains_parent_ref(name: str) -> bool:
    return any(part == ".." for part in Path(name).parts)


def _list_candidates(resolved_root: Path) -> tuple[str, ...]:
    """Directories inside the root (symlinks escaping the root are skipped)."""
    try:
        children = list(resolved_root.iterdir())
    except _FS_ERRORS:
        return ()
    candidates: list[str] = []
    for child in children:
        try:
            resolved = child.resolve()
            if not _inside_root(resolved, resolved_root):
                continue
            if not resolved.is_dir():
                continue
        except _FS_ERRORS:
            continue
        if _is_project(child, resolved_root):
            candidates.append(child.name)
    return tuple(sorted(candidates))


def resolve_project(name: str | None, root: Path) -> ProjectResolution:
    try:
        resolved_root = root.resolve()
    except _FS_ERRORS:
        if name is not None:
            return ProjectResolution(Outcome.OUTSIDE_ROOT)
        return ProjectResolution(Outcome.NO_PROJECTS)

    if name is None:
        if _is_project(resolved_root, resolved_root):
            return ProjectResolution(Outcome.SELECTED, resolved_root)
        candidates = _list_candidates(resolved_root)
        if candidates:
            return ProjectResolution(Outcome.AMBIGUOUS, candidates=candidates)
        return ProjectResolution(Outcome.NO_PROJECTS)

    # FR-004: the name must be a relative path; absolute values are always rejected.
    if Path(name).is_absolute() or _contains_parent_ref(name):
        return ProjectResolution(Outcome.OUTSIDE_ROOT)

    candidate = resolved_root / name
    try:
        resolved_candidate = candidate.resolve()  # resolved once, reused below
        if not _inside_root(resolved_candidate, resolved_root):
            return ProjectResolution(Outcome.OUTSIDE_ROOT)
        if not resolved_candidate.is_dir():
            return ProjectResolution(Outcome.NOT_A_PROJECT)
        if not _is_project(candidate, resolved_root):
            return ProjectResolution(Outcome.NOT_A_PROJECT)
    except _FS_ERRORS:
        return ProjectResolution(Outcome.NOT_A_PROJECT)
    return ProjectResolution(Outcome.SELECTED, resolved_candidate)
