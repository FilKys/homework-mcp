from __future__ import annotations

import re
from collections.abc import Callable
from pathlib import Path
from typing import Any

from specserver.search import (
    _FEATURE_RE,
    _FS_ERRORS,
    _MARKER_PREFIX,
    _feature_dirs,
    _openable,
)

OUTLINE_LIMIT = 20
_RELATED_LIMIT = 20
_STORY_HEADING_RE = re.compile(
    r"^###\s++User\s++Story\s++(\d{1,9})\s*+[-–—]\s++(.+)$",
    re.IGNORECASE,
)
_PRIORITY_TAIL_RE = re.compile(r"\s*+\(\s*+Priority:\s*+(P\d{1,9})\s*+\)\s*+$", re.IGNORECASE)
_ITEM_RE = re.compile(r"^-\s+\*\*(FR|SC)-(\d{1,9})\*\*\s*:\s*(.*)$", re.IGNORECASE)
_TASK_LINE_RE = re.compile(r"^-\s+\[([ xX])\]\s+T(\d{1,9})\s+(.*)$", re.IGNORECASE)
_LABEL_RUN_RE = re.compile(r"^(?:\[(?:P|US\d{1,9})\]\s*+)++", re.IGNORECASE)
_STORIES_RE = re.compile(r"\[US(\d{1,9})\]", re.IGNORECASE)
_OPEN_TASK_RE = re.compile(r"^\s*-\s+\[\s*\]")
_FILE_PATH_RE = re.compile(
    r"(?<![\w./\-])(?:(?:[\w.\-]++/++)++[\w\-]++\.[A-Za-z0-9]++|[\w\-]++\.[A-Za-z]{2,6})"
)
_FR_REF_RE = re.compile(r"\bFR-(\d{1,9})\b", re.IGNORECASE)
_SC_REF_RE = re.compile(r"\bSC-(\d{1,9})\b", re.IGNORECASE)
_US_REF_RE = re.compile(r"\bUS(\d{1,9})\b", re.IGNORECASE)
_HEADING_RE = re.compile(r"^(#{1,6})\s+(.*)$")
_SECTION_RE = re.compile(r"^##\s+(.*)$")
_SCENARIO_LINE_RE = re.compile(r"^\s*\d{1,9}\.\s+(.*)$")
_LIST_ITEM_RE = re.compile(r"^\s*[-*]\s+(.*)$")
_BOLD_MARKER_RE = re.compile(r"\*\*(given|when|then)\*\*", re.IGNORECASE)
_ROOT_DOCS: tuple[str, ...] = ("spec.md", "plan.md", "tasks.md")
_WHY_PREFIX = "**Why this priority**"
_INDEPENDENT_PREFIX = "**Independent Test**"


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


def _rel_path(project: Path, path: Path) -> str:
    try:
        return path.relative_to(project).as_posix()
    except _FS_ERRORS:
        return ""


def _extract_bold_parts(text: str) -> dict[str, str]:
    """Text after each of **Given**, **When**, **Then**; missing parts are empty."""
    matches = list(_BOLD_MARKER_RE.finditer(text))
    parts: dict[str, str] = {"given": "", "when": "", "then": ""}
    for index, match in enumerate(matches):
        end = matches[index + 1].start() if index + 1 < len(matches) else len(text)
        chunk = text[match.end() : end].replace("**", "").strip()
        name = match.group(1).lower()
        parts[name] = f"{parts[name]} {chunk}".strip() if parts[name] else chunk
    return parts


def _parse_stories(lines: list[str]) -> list[dict[str, Any]]:
    stories: list[dict[str, Any]] = []
    seen: set[int] = set()
    section = ""
    current: dict[str, Any] | None = None
    collecting = False
    in_scenarios = False
    description: list[str] = []

    def close_story() -> None:
        nonlocal current, collecting, description
        if current is not None:
            current["description"] = "\n".join(description)
        current = None
        collecting = False
        description = []

    for raw in lines:
        line = raw.rstrip("\n")
        section_match = _SECTION_RE.match(line)
        if section_match:
            close_story()
            section = section_match.group(1).strip()
            in_scenarios = False
            continue
        heading = _HEADING_RE.match(line)
        if heading and len(heading.group(1)) >= 4:
            continue
        story_match = _STORY_HEADING_RE.match(line.strip())
        if story_match and "user scenario" in section.lower():
            close_story()
            number = int(story_match.group(1))
            title = story_match.group(2).strip()
            priority = ""
            priority_match = _PRIORITY_TAIL_RE.search(title)
            if priority_match:
                priority = priority_match.group(1).upper()
                title = title[: priority_match.start()].strip()
            in_scenarios = False
            if number in seen:
                continue
            seen.add(number)
            current = {
                "num": number,
                "id": f"US{number}",
                "title": title,
                "priority": priority,
                "description": "",
                "why": "",
                "independent_test": "",
                "scenarios": [],
            }
            stories.append(current)
            collecting = True
            continue
        if heading:
            close_story()
            if len(heading.group(1)) <= 2:
                in_scenarios = False
            continue
        if current is None:
            continue
        stripped = line.strip()
        lowered = stripped.lower()
        if lowered.startswith(_WHY_PREFIX.lower()):
            current["description"] = "\n".join(description)
            current["why"] = stripped[len(_WHY_PREFIX) :].lstrip(":").strip()
            collecting = False
            in_scenarios = False
            continue
        if lowered.startswith(_INDEPENDENT_PREFIX.lower()):
            current["independent_test"] = stripped[len(_INDEPENDENT_PREFIX) :].lstrip(":").strip()
            in_scenarios = False
            continue
        if lowered.startswith("**acceptance scenarios**"):
            in_scenarios = True
            continue
        if in_scenarios:
            scenario = _SCENARIO_LINE_RE.match(line)
            if scenario:
                parts = _extract_bold_parts(scenario.group(1))
                current["scenarios"].append(
                    {
                        "given": parts["given"],
                        "when": parts["when"],
                        "then": parts["then"],
                    }
                )
            continue
        if collecting and stripped:
            description.append(stripped)
    close_story()
    return stories


def _parse_edge_cases(lines: list[str]) -> list[str]:
    cases: list[str] = []
    level = 0
    for raw in lines:
        line = raw.rstrip("\n")
        heading = _HEADING_RE.match(line)
        if heading:
            depth = len(heading.group(1))
            text = heading.group(2).replace("*", "").strip().lower()
            if depth in (2, 3) and text == "edge cases":
                level = depth
            elif level and depth <= level:
                level = 0
            continue
        if not level:
            continue
        item = _LIST_ITEM_RE.match(line)
        if item:
            cases.append(item.group(1).strip())
    return cases


def _parse_items(lines: list[str]) -> tuple[dict[int, dict[str, str]], dict[int, dict[str, str]]]:
    requirements: dict[int, dict[str, str]] = {}
    criteria: dict[int, dict[str, str]] = {}
    for raw in lines:
        item = _ITEM_RE.match(raw.rstrip("\n"))
        if not item:
            continue
        entry = {"id": f"{item.group(1).upper()}-{item.group(2)}", "text": item.group(3).strip()}
        if item.group(1).upper() == "FR":
            requirements[int(item.group(2))] = entry
        else:
            criteria[int(item.group(2))] = entry
    return requirements, criteria


def _parse_task_line(line: str) -> dict[str, Any] | None:
    match = _TASK_LINE_RE.match(line)
    if not match:
        return None
    rest = match.group(3)
    stories: list[str] = []
    for number in _STORIES_RE.findall(rest):
        label = f"US{number}"
        if label not in stories:
            stories.append(label)
    parallel = False
    label_run = _LABEL_RUN_RE.match(rest)
    if label_run is not None:
        parallel = "[P]" in rest[: label_run.end()].upper()
        rest = rest[label_run.end() :]
    path_match = _FILE_PATH_RE.search(rest)
    return {
        "id": f"T{match.group(2)}",
        "num": int(match.group(2)),
        "done": match.group(1).lower() == "x",
        "parallel": parallel,
        "file": path_match.group(0) if path_match else "",
        "stories": stories,
        "text": rest.strip(),
    }


def _parse_tasks(lines: list[str]) -> tuple[list[dict[str, Any]], int]:
    tasks: list[dict[str, Any]] = []
    open_tasks = 0
    for raw in lines:
        if _OPEN_TASK_RE.match(raw):
            open_tasks += 1
        task = _parse_task_line(raw.rstrip("\n"))
        if task is not None:
            tasks.append(task)
    return tasks, open_tasks


def _open_questions(
    project: Path, directory: Path, files: dict[str, list[str]]
) -> tuple[list[dict[str, Any]], bool]:
    questions: list[dict[str, Any]] = []
    truncated = False
    for name in _ROOT_DOCS:
        lines = files.get(name, [])
        if not lines:
            continue
        path = _rel_path(project, directory / name)
        for number, raw in enumerate(lines, start=1):
            if _MARKER_PREFIX not in raw:
                continue
            if len(questions) >= OUTLINE_LIMIT:
                truncated = True
                break
            questions.append({"path": path, "line": number, "text": raw.strip()})
        if truncated:
            break
    return questions, truncated


def _parse_feature(project: Path, directory: Path) -> dict[str, Any]:
    files = {name: _read_lines(project, directory / name) for name in _ROOT_DOCS}
    requirements, criteria = _parse_items(files["spec.md"])
    stories = _parse_stories(files["spec.md"])
    tasks, open_tasks = _parse_tasks(files["tasks.md"])
    questions, truncated = _open_questions(project, directory, files)
    return {
        "name": directory.name,
        "stories": stories,
        "edge_cases": _parse_edge_cases(files["spec.md"]),
        "requirements": requirements,
        "criteria": criteria,
        "tasks": tasks,
        "open_tasks": open_tasks,
        "open_questions": questions,
        "truncated": truncated,
    }


def _outline(project_name: str, parsed: dict[str, Any]) -> dict[str, Any]:
    return {
        "project": project_name,
        "feature": parsed["name"],
        "kind": "outline",
        "stories": [
            {"id": story["id"], "title": story["title"], "priority": story["priority"]}
            for story in parsed["stories"]
        ],
        "requirements": list(parsed["requirements"].values()),
        "success_criteria": list(parsed["criteria"].values()),
        "open_tasks": parsed["open_tasks"],
        "open_questions": parsed["open_questions"],
        "truncated": parsed["truncated"],
    }


def _story_tasks(story: dict[str, Any], tasks: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [task for task in tasks if f"US{story['num']}" in task["stories"]]


def _task_row(task: dict[str, Any]) -> dict[str, Any]:
    """Task line as in the contract: six fields, without the internal num key."""
    return {key: task[key] for key in ("id", "done", "parallel", "file", "stories", "text")}


def _story_edges(
    story: dict[str, Any], stories: list[dict[str, Any]], edge_cases: list[str]
) -> list[str]:
    """Cases tied to this story by label or title plus cases tied to no story."""
    titles = {item["num"]: item["title"].lower() for item in stories if item["title"]}
    story_title = str(story["title"]).lower()
    picked: list[str] = []
    common: list[str] = []
    for case in edge_cases:
        labeled = {int(number) for number in _US_REF_RE.findall(case)}
        lowered = case.lower()
        owners = [number for number, title in titles.items() if title in lowered]
        if story["num"] in labeled or (story_title and story_title in lowered):
            picked.append(case)
            continue
        if not labeled and not owners:
            common.append(case)
    return picked + common


def _story_text(
    story: dict[str, Any], tasks: list[dict[str, Any]], edge_cases: list[str]
) -> str:
    scenarios = " ".join(
        f"{item['given']} {item['when']} {item['then']}" for item in story["scenarios"]
    )
    task_texts = " ".join(task["text"] for task in tasks)
    return " ".join(
        (
            story["title"],
            story["description"],
            story["why"],
            story["independent_test"],
            scenarios,
            " ".join(edge_cases),
            task_texts,
        )
    )


def _referenced(
    text: str,
    items: dict[int, dict[str, str]],
    pattern: re.Pattern[str],
    prefix: str,
) -> tuple[list[dict[str, str]], list[str]]:
    """Items whose numbers appear in text, in number order, plus missing numbers."""
    seen: dict[int, str] = {}
    for written in pattern.findall(text):
        seen.setdefault(int(written), f"{prefix}{written}")
    found = [items[number] for number in sorted(seen) if number in items]
    missing = [seen[number] for number in sorted(seen) if number not in items]
    return found, missing


def _story_body(story: dict[str, Any], parsed: dict[str, Any]) -> dict[str, Any]:
    tasks = _story_tasks(story, parsed["tasks"])
    edges = _story_edges(story, parsed["stories"], parsed["edge_cases"])
    text = _story_text(story, tasks, edges)
    requirements, missing_fr = _referenced(text, parsed["requirements"], _FR_REF_RE, "FR-")
    criteria, missing_sc = _referenced(text, parsed["criteria"], _SC_REF_RE, "SC-")
    return {
        "id": story["id"],
        "title": story["title"],
        "priority": story["priority"],
        "description": story["description"],
        "why": story["why"],
        "independent_test": story["independent_test"],
        "scenarios": story["scenarios"],
        "edge_cases": edges,
        "requirements": requirements,
        "success_criteria": criteria,
        "tasks": [_task_row(task) for task in tasks],
        "missing_refs": sorted(missing_fr + missing_sc),
    }


def _story_pack_response(
    project_name: str, parsed: dict[str, Any], number: int, user_ref: str
) -> dict[str, Any]:
    for story in parsed["stories"]:
        if story["num"] == number:
            return {
                "project": project_name,
                "feature": parsed["name"],
                "kind": "story",
                "story": _story_body(story, parsed),
            }
    return {"error": "not_found", "message": f"не найдено: {user_ref}"}


def _related_story_numbers(text: str) -> list[int]:
    return sorted({int(number) for number in _US_REF_RE.findall(text)})


def _referred_story_numbers(
    parsed: dict[str, Any], number: int, pattern: re.Pattern[str]
) -> set[int]:
    """Stories whose text mentions the given requirement/criterion number."""
    referred: set[int] = set()
    for story in parsed["stories"]:
        tasks = _story_tasks(story, parsed["tasks"])
        edges = _story_edges(story, parsed["stories"], parsed["edge_cases"])
        if number in {int(found) for found in pattern.findall(_story_text(story, tasks, edges))}:
            referred.add(story["num"])
    return referred


def _related_stories(
    parsed: dict[str, Any], numbers: set[int]
) -> tuple[list[dict[str, Any]], bool]:
    matching = [
        story
        for story in sorted(parsed["stories"], key=lambda item: item["num"])
        if story["num"] in numbers
    ]
    packs = [_story_body(story, parsed) for story in matching[:_RELATED_LIMIT]]
    return packs, len(matching) > _RELATED_LIMIT


def _pack_item(
    project_name: str,
    parsed: dict[str, Any],
    number: int,
    user_ref: str,
    items: dict[int, dict[str, str]],
    kind: str,
    pattern: re.Pattern[str],
) -> dict[str, Any]:
    item = items.get(number)
    if item is None:
        return {"error": "not_found", "message": f"не найдено: {user_ref}"}
    numbers = set(_related_story_numbers(item["text"]))
    numbers |= _referred_story_numbers(parsed, number, pattern)
    related, truncated = _related_stories(parsed, numbers)
    return {
        "project": project_name,
        "feature": parsed["name"],
        "kind": kind,
        "item": dict(item),
        "related_stories": related,
        "truncated": truncated,
    }


def _pack_requirement_response(
    project_name: str, parsed: dict[str, Any], number: int, user_ref: str
) -> dict[str, Any]:
    return _pack_item(
        project_name, parsed, number, user_ref, parsed["requirements"], "requirement", _FR_REF_RE
    )


def _pack_criterion_response(
    project_name: str, parsed: dict[str, Any], number: int, user_ref: str
) -> dict[str, Any]:
    return _pack_item(
        project_name,
        parsed,
        number,
        user_ref,
        parsed["criteria"],
        "success_criterion",
        _SC_REF_RE,
    )


def _pack_task_response(
    project_name: str, parsed: dict[str, Any], number: int, user_ref: str
) -> dict[str, Any]:
    for task in parsed["tasks"]:
        if task["num"] == number:
            requirements, missing_fr = _referenced(
                task["text"], parsed["requirements"], _FR_REF_RE, "FR-"
            )
            criteria, missing_sc = _referenced(
                task["text"], parsed["criteria"], _SC_REF_RE, "SC-"
            )
            related, truncated = _related_stories(
                parsed, {int(value[2:]) for value in task["stories"]}
            )
            return {
                "project": project_name,
                "feature": parsed["name"],
                "kind": "task",
                "task": _task_row(task),
                "requirements": requirements,
                "success_criteria": criteria,
                "missing_refs": sorted(missing_fr + missing_sc),
                "related_stories": related,
                "truncated": truncated,
            }
    return {"error": "not_found", "message": f"не найдено: {user_ref}"}


def _ref_number(value: str, pattern: str) -> int | None:
    match = re.fullmatch(pattern, value.strip(), re.IGNORECASE)
    return int(match.group(1)) if match else None


_SELECTORS: dict[str, tuple[str, Callable[[str, dict[str, Any], int, str], dict[str, Any]]]] = {
    "task": (r"T(\d{1,9})", _pack_task_response),
    "story": (r"US(\d{1,9})", _story_pack_response),
    "requirement": (r"FR-(\d{1,9})", _pack_requirement_response),
    "criterion": (r"SC-(\d{1,9})", _pack_criterion_response),
}


def pack_payload(
    feature: str,
    story: str | None,
    requirement: str | None,
    criterion: str | None,
    task: str | None,
    project_path: Path,
    project_name: str,
) -> dict[str, Any]:
    """Outline of a Spec Kit feature or one story/requirement/criterion/task pack."""
    try:
        project = project_path.resolve()
    except _FS_ERRORS:
        project = project_path

    token = feature.strip()
    directory: Path | None = None
    if token and _FEATURE_RE.match(token):
        dirs = _feature_dirs(project, token)
        if len(dirs) > 1:
            return {"error": "ambiguous_feature", "features": sorted(item.name for item in dirs)}
        directory = dirs[0] if dirs else None
    if directory is None:
        return {"error": "not_found", "message": f"фича не найдена: {feature}"}
    parsed = _parse_feature(project, directory)

    values: dict[str, str | None] = {
        "task": task,
        "story": story,
        "requirement": requirement,
        "criterion": criterion,
    }
    for name, (pattern, builder) in _SELECTORS.items():
        value = values[name]
        if value is None or not value.strip():
            continue
        number = _ref_number(value, pattern)
        if number is None:
            return {"error": "invalid_ref", "message": f"неверный формат: {value.strip()}"}
        return builder(project_name, parsed, number, value.strip())
    return _outline(project_name, parsed)
