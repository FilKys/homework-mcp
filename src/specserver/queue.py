from __future__ import annotations

import re
import unicodedata
from pathlib import Path
from typing import Any

from specserver.pack import _parse_task_line
from specserver.search import _FEATURE_RE, _FS_ERRORS, _feature_dirs, _openable

_PHASE_HEADING_RE = re.compile(r"^##\s++Phase(?:\s++(\d{1,9}))?\s*+:\s*+(.*)$", re.IGNORECASE)
_BRANCH_RE = re.compile(r"^\d{1,6}-[\w-]+$")
_BRANCH_PREFIX_RE = re.compile(r"^ref:\s+refs/heads/(.+)$", re.IGNORECASE)
_STORY_RE = re.compile(r"\bUser\s++Story\s++(\d{1,9})\b", re.IGNORECASE)
_EARLY_IDS: tuple[tuple[str, str], ...] = (
    ("setup", "setup"),
    ("setup", "подготовк"),
    ("foundational", "foundational"),
    ("foundational", "фундамент"),
)
_EMOJI_RE = re.compile(
    "[\U0001f000-\U0001faff\U00002600-\U000027bf\U0001f1e6-\U0001f1ff\ufe0f\u200d*]"
)


def _read_lines(project: Path, path: Path) -> list[str]:
    """Lines of a regular file inside the project; unreadable files are empty."""
    resolved = _openable(project, path)
    if resolved is None:
        return []
    try:
        with resolved.open(encoding="utf-8-sig", errors="replace") as handle:
            return handle.readlines()
    except _FS_ERRORS:
        return []


def _clean_signature(text: str) -> str:
    """Phase title without asterisks and emoji, trimmed."""
    return _EMOJI_RE.sub("", text).strip()


def _early_id(signature: str) -> str | None:
    lowered = signature.lower()
    for phase_id, prefix in _EARLY_IDS:
        if lowered.startswith(prefix):
            return phase_id
    return None


def _phase_id(signature: str, number: str | None, ordinal: int) -> str:
    early = _early_id(signature)
    if early is not None:
        return early
    story = _STORY_RE.search(signature)
    if story is not None:
        return f"US{story.group(1)}"
    if number is not None:
        return f"phase-{number}"
    return f"phase-{ordinal}"


def _task_row(task: dict[str, Any], phase: str) -> dict[str, Any]:
    """Task line as in the contract: exactly five fields."""
    return {
        "id": task["id"],
        "text": task["text"],
        "parallel": task["parallel"],
        "file": task["file"],
        "phase": phase,
    }


def _parse_phases(lines: list[str]) -> list[dict[str, Any]]:
    """Phases in document order; tasks before the first heading go to setup."""
    phases: list[dict[str, Any]] = []
    current: dict[str, Any] | None = None
    for raw in lines:
        heading = _PHASE_HEADING_RE.match(raw.rstrip("\n"))
        if heading:
            title = _clean_signature(heading.group(2))
            current = {
                "id": _phase_id(title, heading.group(1), len(phases) + 1),
                "title": title,
                "tasks": [],
            }
            phases.append(current)
            continue
        task = _parse_task_line(raw.rstrip("\n"))
        if task is None:
            continue
        if current is None:
            current = {"id": "setup", "title": "setup", "tasks": []}
            phases.append(current)
        current["tasks"].append(task)
    return phases


def _is_closed(phase: dict[str, Any]) -> bool:
    return all(task["done"] for task in phase["tasks"])


def _checkpoint(phase: dict[str, Any]) -> dict[str, Any]:
    tasks = phase["tasks"]
    return {
        "id": phase["id"],
        "title": phase["title"],
        "done": sum(1 for task in tasks if task["done"]),
        "total": len(tasks),
    }


def _split_queue(
    phase: dict[str, Any],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    tasks: list[dict[str, Any]] = []
    parallel: list[dict[str, Any]] = []
    for task in phase["tasks"]:
        if task["done"]:
            continue
        row = _task_row(task, phase["id"])
        if task["parallel"]:
            parallel.append(row)
        else:
            tasks.append(row)
    return tasks, parallel


def _queue(phases: list[dict[str, Any]]) -> dict[str, Any]:
    """Open tasks of the first unclosed phase and its checkpoint."""
    early = [phase for phase in phases if _early_id(phase["title"]) is not None]
    stories = [phase for phase in phases if _early_id(phase["title"]) is None]
    queue: dict[str, Any] | None = None
    for group in (early, stories):
        for phase in group:
            if not _is_closed(phase):
                queue = phase
                break
        if queue is not None:
            break
    if queue is not None:
        tasks, parallel = _split_queue(queue)
        return {
            "checkpoint": _checkpoint(queue),
            "tasks": tasks,
            "parallel": parallel,
            "done": False,
            "message": "",
        }
    if not phases:
        return {
            "checkpoint": None,
            "tasks": [],
            "parallel": [],
            "done": True,
            "message": "открытых задач нет",
        }
    last = phases[-1]
    return {
        "checkpoint": _checkpoint(last),
        "tasks": [],
        "parallel": [],
        "done": True,
        "message": f"открытых задач нет; последняя пройденная фаза: {last['id']}",
    }


def _head_exists(path: Path) -> bool | None:
    """True/False when the HEAD path is missing, None when it exists but is not readable."""
    try:
        path.lstat()
    except (FileNotFoundError, NotADirectoryError):
        return False
    except _FS_ERRORS:
        return None
    return True


def _read_branch(project: Path) -> tuple[str | None, str]:
    """Branch name from .git/HEAD or a failure reason."""
    path = project / ".git" / "HEAD"
    exists = _head_exists(path)
    if exists is False:
        return None, "no_branch"
    head = _openable(project, path)
    if exists is None or head is None:
        return None, "branch_unreadable"
    try:
        content = head.read_text(encoding="utf-8-sig", errors="replace").strip()
    except _FS_ERRORS:
        return None, "branch_unreadable"
    match = _BRANCH_PREFIX_RE.match(content)
    if not match:
        return None, "branch_unreadable"
    name = match.group(1).strip()
    if not _BRANCH_RE.match(name):
        return name, "branch_not_feature"
    return name, ""


def _feature_error(feature: str, dirs: list[Path]) -> dict[str, Any] | None:
    if len(dirs) > 1:
        return {"error": "ambiguous_feature", "features": sorted(item.name for item in dirs)}
    if not dirs:
        return {"error": "not_found", "message": f"фича не найдена: {feature}"}
    return None


_BRANCH_REASONS: dict[str, str] = {
    "branch_unreadable": "назовите фичу: ветка проекта не читается",
    "branch_not_feature": "назовите фичу: ветка {name} не называет фичу",
    "no_branch": "назовите фичу: у проекта нет текущей ветки",
}
_UNSAFE_CATEGORIES = {"Cc", "Cf", "Cs", "Zl", "Zp"}
_NAME_LIMIT = 200


def _message_name(name: str) -> str:
    """Branch name for a failure text: control characters removed, capped."""
    cleaned = "".join(
        char for char in name if unicodedata.category(char) not in _UNSAFE_CATEGORIES
    )[:_NAME_LIMIT]
    return cleaned or "?"


def _branch_required(reason: str, branch: str) -> dict[str, Any]:
    message = _BRANCH_REASONS[reason].format(name=_message_name(branch))
    return {"error": "feature_required", "reason": reason, "message": message}


def _success(
    project_name: str,
    directory: Path,
    source: str,
    branch: str,
    phases: list[dict[str, Any]],
) -> dict[str, Any]:
    answer = _queue(phases)
    return {
        "project": project_name,
        "feature": directory.name,
        "kind": "next_tasks",
        "source": source,
        "branch": branch,
        "checkpoint": answer["checkpoint"],
        "tasks": answer["tasks"],
        "parallel": answer["parallel"],
        "done": answer["done"],
        "message": answer["message"],
    }


def queue_payload(feature: str | None, project_path: Path, project_name: str) -> dict[str, Any]:
    """Queue of open next tasks of a named feature or the project's branch."""
    try:
        project = project_path.resolve()
    except _FS_ERRORS:
        project = project_path

    token = (feature or "").strip()
    if token:
        if not _FEATURE_RE.match(token):
            return {"error": "not_found", "message": f"фича не найдена: {feature}"}
        dirs = _feature_dirs(project, token)
        error = _feature_error(feature, dirs)
        if error is not None:
            return error
        return _success(
            project_name,
            dirs[0],
            "name",
            "",
            _parse_phases(_read_lines(project, dirs[0] / "tasks.md")),
        )

    branch, reason = _read_branch(project)
    if reason:
        return _branch_required(reason, branch or "")
    number = branch.split("-", 1)[0]
    dirs = _feature_dirs(project, number)
    if not dirs:
        return _branch_required("branch_not_feature", branch)
    if len(dirs) == 1:
        resolved = dirs[0]
    else:
        exact = [directory for directory in dirs if directory.name == branch]
        if not exact:
            return {"error": "ambiguous_feature", "features": sorted(item.name for item in dirs)}
        resolved = exact[0]
    return _success(
        project_name,
        resolved,
        "branch",
        branch,
        _parse_phases(_read_lines(project, resolved / "tasks.md")),
    )
