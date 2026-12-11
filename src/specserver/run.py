"""Прогон проверок из белого списка (`run_allowed`)."""

from __future__ import annotations

import asyncio
import json
import sys
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Any

from specserver.search import _FS_ERRORS

CHECK_TIMEOUT = 120.0
OUTPUT_LIMIT = 8000
_CATALOG: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("pytest", (sys.executable, "-m", "pytest")),
    ("ruff check", (sys.executable, "-m", "ruff", "check")),
)
_CHECKS_FILE = ".specify/checks.json"
_BUSY_LOCKS: dict[Path, bool] = {}
_LAUNCHER: Callable[..., Awaitable[Any]] = asyncio.create_subprocess_exec
_UNKNOWN_CHECK = "имя не из каталога проверок: доступны pytest и ruff check"
_BUSY_MESSAGE = "занято: по этому проекту уже идёт прогон"
_KILL_WAIT = 5.0


def _reject(check: str, message: str) -> dict[str, Any]:
    return {"status": "rejected", "check": check, "message": message}


def _find_entry(check: str) -> tuple[str, tuple[str, ...]] | None:
    """Catalog entry whose name equals the request verbatim after trim."""
    token = check.strip()
    for name, argv in _CATALOG:
        if name == token:
            return name, argv
    return None


def _read_enabled(project: Path) -> list[str] | str:
    """Enabled check names from .specify/checks.json; missing file means all.

    Returns a failure reason string on a malformed file.
    """
    path = project / _CHECKS_FILE
    try:
        text = path.read_text(encoding="utf-8-sig", errors="replace")
    except (FileNotFoundError, NotADirectoryError):
        return [name for name, _ in _CATALOG]
    except _FS_ERRORS as exc:
        return f"файл {_CHECKS_FILE} не разобран: {exc}"
    try:
        data = json.loads(text)
    except ValueError as exc:
        return f"файл {_CHECKS_FILE} не разобран: не JSON ({exc})"
    if not isinstance(data, dict) or "enabled" not in data:
        return f"файл {_CHECKS_FILE} не разобран: нет ключа enabled"
    names = data["enabled"]
    if not isinstance(names, list) or not all(isinstance(item, str) for item in names):
        return f"файл {_CHECKS_FILE} не разобран: enabled должен быть списком строк"
    known = [name for name, _ in _CATALOG]
    seen: list[str] = []
    for item in names:
        if item not in known:
            return f"файл {_CHECKS_FILE} не разобран: неизвестное имя {item}"
        if item in seen:
            return f"файл {_CHECKS_FILE} не разобран: дубликат {item}"
        seen.append(item)
    return seen


async def _run_process(
    argv: tuple[str, ...],
    project: Path,
    timeout: float = CHECK_TIMEOUT,
    output_limit: int = OUTPUT_LIMIT,
) -> dict[str, Any]:
    """Run one check without a shell; kill on timeout, trim combined output."""
    try:
        proc = await _LAUNCHER(
            *argv,
            cwd=project,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
    except (OSError, ValueError) as exc:
        return {
            "status": "failed",
            "check": "",
            "exit_code": None,
            "output": f"прогон не стартовал: {exc}",
            "truncated": False,
        }
    stdout = stderr = b""
    try:
        stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout)
    except BaseException as exc:
        proc.kill()
        try:
            stdout, stderr = await asyncio.wait_for(proc.communicate(), _KILL_WAIT)
        except TimeoutError:
            pass
        if isinstance(exc, asyncio.CancelledError):
            raise
        if isinstance(exc, TimeoutError):
            output = stdout.decode("utf-8", errors="replace") + stderr.decode(
                "utf-8", errors="replace"
            )
            trimmed, truncated = _trim_output(output, output_limit)
            return {
                "status": "timeout",
                "check": "",
                "output": trimmed,
                "truncated": truncated,
            }
        raise
    code = proc.returncode or 0
    output = stdout.decode("utf-8", errors="replace") + stderr.decode(
        "utf-8", errors="replace"
    )
    trimmed, truncated = _trim_output(output, output_limit)
    status = "ok" if code == 0 else "failed"
    return {
        "status": status,
        "check": "",
        "exit_code": code,
        "output": trimmed,
        "truncated": truncated,
    }


def _trim_output(output: str, output_limit: int) -> tuple[str, bool]:
    """First output_limit characters, with a tail mark when cut."""
    if len(output) <= output_limit:
        return output, False
    mark = f"… вывод обрезан (показаны первые {output_limit} символов)"
    return output[: max(output_limit - len(mark), 0)] + mark, True


async def run_payload(
    check: str,
    project_path: Path,
    timeout: float = CHECK_TIMEOUT,
    output_limit: int = OUTPUT_LIMIT,
) -> dict[str, Any]:
    """Run a whitelisted check in the project; refusals start no process."""
    entry = _find_entry(check)
    if entry is None:
        return _reject(check, _UNKNOWN_CHECK)
    name, argv = entry

    enabled = _read_enabled(project_path)
    if isinstance(enabled, str):
        return _reject(name, enabled)
    if name not in enabled:
        return _reject(
            name,
            f"проверка выключена файлом {_CHECKS_FILE} проекта",
        )

    key = project_path.resolve()
    if key in _BUSY_LOCKS:
        return {"status": "busy", "check": name, "message": _BUSY_MESSAGE}
    _BUSY_LOCKS[key] = True
    try:
        result = await _run_process(argv, project_path, timeout, output_limit)
    finally:
        _BUSY_LOCKS.pop(key, None)
    result["check"] = name
    return result
