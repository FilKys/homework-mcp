"""Unit tests for src/specserver/run.py run_payload (spec 005, T007/T009/T011)."""

import asyncio
import json
import sys
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pytest

from specserver import run
from specserver.run import run_payload


@dataclass
class FakeProc:
    """Process stub: awaits a delay, then reports a canned result."""

    returncode: int
    out: bytes = b""
    err: bytes = b""
    delay: float = 0.0
    killed: bool = field(default=False, init=False)

    async def communicate(self) -> tuple[bytes, bytes]:
        if self.killed:
            return self.out, self.err
        await asyncio.sleep(self.delay)
        return self.out, self.err

    def kill(self) -> None:
        self.killed = True


@dataclass
class Recorder:
    """Fake launcher: counts calls, replays canned processes."""

    procs: list[FakeProc]
    calls: list[tuple[tuple[str, ...], Path]] = field(default_factory=list)
    started: asyncio.Event = field(default_factory=asyncio.Event)

    async def __call__(self, *argv: str, **kwargs: Any) -> FakeProc:
        self.calls.append((argv, kwargs.get("cwd")))
        self.started.set()
        proc = self.procs.pop(0) if self.procs else FakeProc(0)
        return proc


def make_project(tmp_path: Path, name: str = "proj") -> Path:
    project = tmp_path / name
    (project / "specs").mkdir(parents=True)
    return project


def write_checks(project: Path, payload: Any) -> None:
    """Write .specify/checks.json; a non-str payload is dumped as JSON."""
    base = project / ".specify"
    base.mkdir(parents=True, exist_ok=True)
    text = payload if isinstance(payload, str) else json.dumps(payload)
    (base / "checks.json").write_text(text, encoding="utf-8")


def run_sync(coro_factory: Callable[[], Awaitable[dict]]) -> dict:
    return asyncio.run(coro_factory())


# T007 [US1] — каталог: pytest с включённой записью даёт ok/failed с текстом вывода


def test_pytest_ok_with_output_and_exit_code(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    project = make_project(tmp_path)
    rec = Recorder([FakeProc(0, b"all good\n", b"")])
    monkeypatch.setattr(run, "_LAUNCHER", rec)
    res = run_sync(lambda: run_payload("pytest", project))
    assert res["status"] == "ok"
    assert res["check"] == "pytest"
    assert res["exit_code"] == 0
    assert res["output"] == "all good\n"
    assert res["truncated"] is False
    argv, cwd = rec.calls[0]
    assert argv == (sys.executable, "-m", "pytest")
    assert cwd == project


def test_pytest_failed_carries_output_and_nonzero_code(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    project = make_project(tmp_path)
    monkeypatch.setattr(run, "_LAUNCHER", Recorder([FakeProc(1, b"", b"boom\n")]))
    res = run_sync(lambda: run_payload("pytest", project))
    assert res["status"] == "failed"
    assert res["check"] == "pytest"
    assert res["exit_code"] == 1
    assert res["output"] == "boom\n"


def test_ruff_check_passes_through_catalog_argv(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    project = make_project(tmp_path)
    rec = Recorder([FakeProc(0, b"All checks passed!\n")])
    monkeypatch.setattr(run, "_LAUNCHER", rec)
    res = run_sync(lambda: run_payload("ruff check", project))
    assert res["status"] == "ok" and res["check"] == "ruff check"
    assert rec.calls[0][0] == (sys.executable, "-m", "ruff", "check")


# T007 [US1] — имена не из каталога: rejected, процесс не запускался


@pytest.mark.parametrize(
    "check",
    [
        "make test",
        "ruff check --fix",
        "pytest -x",
        "",
        "   ",
        "pytest --watch",
        "uvicorn serve --daemon",
    ],
)
def test_unknown_name_is_rejected_and_starts_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, check: str
) -> None:
    project = make_project(tmp_path)
    rec = Recorder([])
    monkeypatch.setattr(run, "_LAUNCHER", rec)
    res = run_sync(lambda: run_payload(check, project))
    assert res["status"] == "rejected", check
    assert res["check"] == check, "SC-001: the request is echoed verbatim"
    assert res["message"] == "имя не из каталога проверок: доступны pytest и ruff check"
    assert "exit_code" not in res and "output" not in res
    assert rec.calls == [], "FR-003: no process was ever launched"


# T009 [US2] — файл сужения .specify/checks.json


def test_narrowing_file_disables_ruff_but_allows_pytest(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    project = make_project(tmp_path)
    write_checks(project, {"enabled": ["pytest"]})
    rec = Recorder([FakeProc(0, b"ok\n")])
    monkeypatch.setattr(run, "_LAUNCHER", rec)
    ruff = run_sync(lambda: run_payload("ruff check", project))
    assert ruff["status"] == "rejected"
    assert ruff["check"] == "ruff check"
    assert ruff["message"] == "проверка выключена файлом .specify/checks.json проекта"
    assert rec.calls == [], "disabled check starts no process"
    res = run_sync(lambda: run_payload("pytest", project))
    assert res["status"] == "ok"
    assert len(rec.calls) == 1, "US2-1: pytest still runs"


def test_narrowing_file_with_foreign_name_rejects_everything(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    project = make_project(tmp_path)
    write_checks(project, {"enabled": ["make test"]})
    rec = Recorder([])
    monkeypatch.setattr(run, "_LAUNCHER", rec)
    res = run_sync(lambda: run_payload("pytest", project))
    assert res["status"] == "rejected"
    assert "make test" in res["message"]
    assert rec.calls == []


def test_no_checks_file_leaves_both_checks_enabled(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    project = make_project(tmp_path)
    rec = Recorder([FakeProc(0), FakeProc(0)])
    monkeypatch.setattr(run, "_LAUNCHER", rec)
    assert run_sync(lambda: run_payload("pytest", project))["status"] == "ok"
    assert run_sync(lambda: run_payload("ruff check", project))["status"] == "ok"
    assert len(rec.calls) == 2


@pytest.mark.parametrize("check", ["pytest", "ruff check"])
def test_empty_enabled_list_rejects_every_check(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, check: str
) -> None:
    """Edge Case: {"enabled": []} turns both catalog checks off; no process starts."""
    project = make_project(tmp_path)
    write_checks(project, {"enabled": []})
    rec = Recorder([])
    monkeypatch.setattr(run, "_LAUNCHER", rec)
    res = run_sync(lambda: run_payload(check, project))
    assert res["status"] == "rejected"
    assert res["check"] == check
    assert res["message"] == "проверка выключена файлом .specify/checks.json проекта"
    assert "exit_code" not in res and "output" not in res
    assert rec.calls == [], "an empty enabled list starts no process"


@pytest.mark.parametrize(
    "payload",
    [
        "not json at all {",
        "[]",
        "{}",
        {"enabled": "pytest"},
        {"enabled": [123]},
        {"enabled": ["pytest", "pytest"]},
        {"enabled": ["ruff check", "make test"]},
        {"other": ["pytest"]},
    ],
)
def test_malformed_checks_file_rejects_with_reason(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, payload: Any
) -> None:
    project = make_project(tmp_path)
    write_checks(project, payload)
    rec = Recorder([])
    monkeypatch.setattr(run, "_LAUNCHER", rec)
    res = run_sync(lambda: run_payload("pytest", project))
    assert res["status"] == "rejected"
    assert res["check"] == "pytest"
    assert res["message"].startswith("файл .specify/checks.json не разобран:"), payload
    assert rec.calls == [], "FR-004: malformed file means no process"


# T011 [US3] — блокировка проекта на время прогона


def test_busy_lock_same_project_other_project_free(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    slow, fast = make_project(tmp_path, "slow"), make_project(tmp_path, "fast")
    rec = Recorder([FakeProc(0, b"slow done\n", delay=0.3), FakeProc(0, b"fast done\n")])
    monkeypatch.setattr(run, "_LAUNCHER", rec)

    async def scenario() -> tuple[dict, dict, dict, dict]:
        first = asyncio.create_task(run_payload("pytest", slow))
        await rec.started.wait()
        second = await run_payload("pytest", slow)
        other = await run_payload("pytest", fast)
        done = await first
        again = await run_payload("pytest", slow)
        return second, other, done, again

    second, other, done, again = run_sync(lambda: scenario())
    assert second["status"] == "busy"
    assert second["check"] == "pytest"
    assert second["message"] == "занято: по этому проекту уже идёт прогон"
    assert "exit_code" not in second and "output" not in second
    assert other["status"] == "ok", "US3-2: another project runs while this one is busy"
    assert done["status"] == "ok"
    assert again["status"] == "ok", "US3-3: the project is free after the run ends"
    assert len(rec.calls) == 3, "SC-003: the busy request started no new process"


def test_failed_check_releases_the_project(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    project = make_project(tmp_path)
    monkeypatch.setattr(run, "_LAUNCHER", Recorder([FakeProc(1, b"err\n"), FakeProc(0)]))
    first = run_sync(lambda: run_payload("pytest", project))
    assert first["status"] == "failed"
    second = run_sync(lambda: run_payload("pytest", project))
    assert second["status"] == "ok", "a failed run must not leave the project busy"


# T011 [US3] — предел времени и обрезка вывода


def test_timeout_kills_process_and_frees_project(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    project = make_project(tmp_path)
    proc = FakeProc(0, b"partial\n", b"tail\n", delay=5.0)
    monkeypatch.setattr(run, "_LAUNCHER", Recorder([proc, FakeProc(0)]))
    res = run_sync(lambda: run_payload("pytest", project, timeout=0.05))
    assert res["status"] == "timeout"
    assert res["check"] == "pytest"
    assert "exit_code" not in res
    assert "partial\n" in res["output"], "partial output collected after the kill"
    assert "tail\n" in res["output"], "stderr joins stdout in the timeout answer"
    assert res["truncated"] is False, "the short partial output fits the limit"
    assert proc.killed is True, "the process is killed on timeout"
    assert run_sync(lambda: run_payload("pytest", project))["status"] == "ok", (
        "FR-010: timeout frees the project"
    )


def test_timeout_truncates_big_partial_output(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A large partial output on timeout is trimmed against the actual limit."""

    project = make_project(tmp_path)
    proc = FakeProc(0, b"y" * 200, delay=5.0)
    monkeypatch.setattr(run, "_LAUNCHER", Recorder([proc, FakeProc(0)]))
    res = run_sync(lambda: run_payload("pytest", project, timeout=0.05, output_limit=50))
    assert res["status"] == "timeout"
    assert res["truncated"] is True
    assert res["output"].endswith("… вывод обрезан (показаны первые 50 символов)")
    assert len(res["output"]) <= 50


def test_output_is_trimmed_with_truncation_mark(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    project = make_project(tmp_path)
    big = b"x" * 200
    monkeypatch.setattr(run, "_LAUNCHER", Recorder([FakeProc(0, big, big)]))
    res = run_sync(lambda: run_payload("pytest", project, output_limit=50))
    assert res["truncated"] is True
    assert res["output"].endswith("… вывод обрезан (показаны первые 50 символов)")
    assert "50" in res["output"], "the mark names the actual limit"
    assert len(res["output"]) <= 50, "the trimmed answer never exceeds the limit"
    assert res["status"] == "ok"


def test_output_within_limit_is_not_trimmed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    project = make_project(tmp_path)
    monkeypatch.setattr(run, "_LAUNCHER", Recorder([FakeProc(0, b"short\n")]))
    res = run_sync(lambda: run_payload("pytest", project, output_limit=50))
    assert res["truncated"] is False
    assert res["output"] == "short\n"


def test_failed_launch_reports_none_exit_code(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A launcher that cannot start the process answers failed with exit_code None."""

    async def broken_launcher(*argv: str, **kwargs: Any) -> None:
        raise OSError("no such executable")

    project = make_project(tmp_path)
    monkeypatch.setattr(run, "_LAUNCHER", broken_launcher)
    res = run_sync(lambda: run_payload("pytest", project))
    assert res["status"] == "failed"
    assert res["check"] == "pytest"
    assert res["exit_code"] is None
    assert res["output"].startswith("прогон не стартовал:")
    assert res["truncated"] is False
