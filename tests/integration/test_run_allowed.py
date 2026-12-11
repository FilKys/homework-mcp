"""Integration tests (T008, T010, T012): run_allowed tool over HTTP against the real ASGI app.

Spec 005 / FR-001, FR-003, FR-004, FR-005 / SC-003, SC-004: the `run_allowed`
tool runs a whitelisted check (`pytest` or `ruff check`) in the resolved
project and reports the outcome through tools/call over streamable HTTP,
following the contract (specs/005-run-allowed/contracts/mcp.md). Names outside
the catalog and project refusals of slice 001 answer without starting a run.

The tests run the real ASGI app through httpx.ASGITransport (no socket needed).
httpx.ASGITransport does not run the ASGI lifespan protocol, so the fixture drives
the outer app's lifespan (which runs the FastMCP session manager) manually.
"""

from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

import httpx

from specserver.server import SESSION_HEADER, create_app

PROTOCOL_VERSION = "2025-03-26"
BASE_URL = "http://127.0.0.1:8000"  # Host must carry a port (FastMCP rebinding protection)
MCP_PATH = "/mcp"

UNKNOWN_CHECK_MESSAGE = "имя не из каталога проверок: доступны pytest и ruff check"
NARROWED_MESSAGE = "проверка выключена файлом .specify/checks.json проекта"
BUSY_MESSAGE = "занято: по этому проекту уже идёт прогон"

GOOD_PY = "value = 1\n"
BAD_PY = "def broken(:\n"
OK_TEST_PY = "def test_ok():\n    assert True\n"
SLOW_TEST_PY = "import time\n\n\ndef test_slow():\n    time.sleep(1.5)\n"


@asynccontextmanager
async def _app_lifespan(app: Any) -> AsyncIterator[None]:
    """Drive the ASGI lifespan protocol of the app (session manager task group)."""
    scope = {"type": "lifespan", "asgi": {"version": "3.0"}}
    queue: asyncio.Queue = asyncio.Queue()
    await queue.put({"type": "lifespan.startup"})
    started = asyncio.Event()

    async def receive() -> dict[str, str]:
        return await queue.get()

    async def send(message: dict[str, str]) -> None:
        if message["type"] == "lifespan.startup.complete":
            started.set()

    task = asyncio.create_task(app(scope, receive, send))
    await asyncio.wait_for(started.wait(), timeout=5)
    try:
        yield
    finally:
        await queue.put({"type": "lifespan.shutdown"})
        await asyncio.wait_for(task, timeout=5)


def _rpc(id_: int, method: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
    message: dict[str, Any] = {"jsonrpc": "2.0", "id": id_, "method": method}
    if params is not None:
        message["params"] = params
    return message


def _notification(method: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
    message: dict[str, Any] = {"jsonrpc": "2.0", "method": method}
    if params is not None:
        message["params"] = params
    return message


def _parse_body(response: httpx.Response) -> dict[str, Any]:
    """Parse a JSON or SSE (text/event-stream) response body into a JSON-RPC message."""
    content_type = response.headers.get("content-type", "")
    if "text/event-stream" in content_type:
        for line in response.text.splitlines():
            if line.startswith("data:"):
                data = line[len("data:") :].strip()
                if data:
                    return json.loads(data)
        raise AssertionError(f"no SSE data event in response: {response.text!r}")
    return json.loads(response.text)


class McpClient:
    """Minimal MCP streamable-HTTP client over httpx ASGITransport, one session."""

    def __init__(self, app: Any, client_name: str) -> None:
        self._client_name = client_name
        self._transport = httpx.ASGITransport(app=app)
        self.session_id: str | None = None

    async def initialize(self) -> dict[str, Any]:
        async with httpx.AsyncClient(transport=self._transport, base_url=BASE_URL) as client:
            response = await client.post(
                MCP_PATH,
                json=_rpc(
                    1,
                    "initialize",
                    {
                        "protocolVersion": PROTOCOL_VERSION,
                        "capabilities": {},
                        "clientInfo": {"name": self._client_name, "version": "0.0.1"},
                    },
                ),
                headers={"Accept": "application/json, text/event-stream"},
            )
        assert response.status_code == 200, response.text
        result = _parse_body(response)
        assert result["id"] == 1
        self.session_id = response.headers.get(SESSION_HEADER)
        return result

    async def notify_initialized(self) -> None:
        assert self.session_id is not None, "initialize() must run before notifications"
        async with httpx.AsyncClient(transport=self._transport, base_url=BASE_URL) as client:
            response = await client.post(
                MCP_PATH,
                json=_notification("notifications/initialized"),
                headers={
                    "Accept": "application/json, text/event-stream",
                    SESSION_HEADER: self.session_id,
                },
            )
        assert response.status_code in (200, 202, 204), response.text

    async def call_tool(self, name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        assert self.session_id is not None, "initialize() must run before tools/call"
        async with httpx.AsyncClient(transport=self._transport, base_url=BASE_URL) as client:
            response = await client.post(
                MCP_PATH,
                json=_rpc(2, "tools/call", {"name": name, "arguments": arguments}),
                headers={
                    "Accept": "application/json, text/event-stream",
                    SESSION_HEADER: self.session_id,
                },
            )
        assert response.status_code == 200, response.text
        result = _parse_body(response)
        assert result["id"] == 2
        return result


def _tool_payload(result: dict[str, Any]) -> dict[str, Any]:
    """Extract the JSON payload produced by a tool from a tools/call result."""
    content = result["result"]["content"]
    assert isinstance(content, list) and content, result
    first = content[0]
    if first.get("type") == "text":
        return json.loads(first["text"])
    return first


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


CACHE_DIRS = {"__pycache__", ".pytest_cache", ".ruff_cache"}


def _snapshot(root: Path) -> dict[str, str]:
    """Content of `specs/` and `.specify/` under root, cache dirs excluded (SC-004)."""

    def clean(node: Path) -> list[Path]:
        return sorted(
            (p for p in node.iterdir() if p.name not in CACHE_DIRS),
            key=lambda p: p.name,
        )

    snapshot: dict[str, str] = {}
    for area in ("specs", ".specify"):
        base = root / area
        if not base.is_dir():
            continue
        for path in sorted(base.rglob("*")):
            if any(part in CACHE_DIRS for part in path.relative_to(root).parts):
                continue
            if path.is_file():
                snapshot[str(path.relative_to(root))] = path.read_text(encoding="utf-8")
            elif path.is_dir() and not any(clean(path)):
                snapshot[str(path.relative_to(root)) + "/"] = ""
    return snapshot


def _make_project(root: Path, name: str | None = None) -> None:
    """A resolvable project (feature tree) in `root` itself, or in `name` when given."""
    base = root / name if name else root
    _write(base / "specs" / "005-run" / "spec.md", "# 005-run\n")


def _make_two_projects(root: Path) -> None:
    """Two projects: alpha with the feature, beta with an unrelated spec tree."""
    _make_project(root, "alpha")
    _write(root / "beta" / "specs" / "010-x" / "spec.md", "# 010-x\n")
    _write(root / "plain" / "readme.md", "# not a project\n")


async def _call_tool(
    app: Any, calls: list[tuple[str, dict[str, Any]]], client_name: str = "run-allowed-test"
) -> list[dict[str, Any]]:
    """Run tools/call for each (name, arguments) pair in one MCP session."""
    client = McpClient(app, client_name)
    async with _app_lifespan(app):
        await client.initialize()
        await client.notify_initialized()
        payloads = [_tool_payload(await client.call_tool(name, args)) for name, args in calls]
    return payloads


def _run(root: Path, arguments: dict[str, Any]) -> dict[str, Any]:
    return asyncio.run(_call_tool(create_app(str(root)), [("run_allowed", arguments)]))[0]


def test_ruff_check_reports_pass_and_fail(tmp_path: Path) -> None:
    """T008, FR-001: ruff check answers ok on clean code, failed with output on broken code."""

    clean = tmp_path / "clean"
    _make_project(clean)
    _write(clean / "good.py", GOOD_PY)
    passed = _run(clean, {"check": "ruff check"})

    assert passed["status"] == "ok"
    assert passed["check"] == "ruff check"
    assert passed["exit_code"] == 0
    assert passed["truncated"] is False
    assert passed["output"] != ""

    broken = tmp_path / "broken"
    _make_project(broken)
    _write(broken / "bad.py", BAD_PY)
    failed = _run(broken, {"check": "ruff check"})

    assert failed["status"] == "failed"
    assert failed["check"] == "ruff check"
    assert failed["exit_code"] != 0
    assert "bad.py" in failed["output"]


def test_pytest_reports_pass(tmp_path: Path) -> None:
    """T008, FR-001: pytest on a project with a passing test answers ok.

    SC-004: the run writes nothing into the project's specs/ and .specify/
    (cache dirs like __pycache__, .pytest_cache, .ruff_cache are excluded).
    """

    _make_project(tmp_path)
    _write(tmp_path / "test_ok.py", OK_TEST_PY)
    before = _snapshot(tmp_path)
    payload = _run(tmp_path, {"check": "pytest"})
    after = _snapshot(tmp_path)

    assert before == after, "SC-004: the check must not modify specs/ or .specify/"
    assert payload["status"] == "ok"
    assert payload["check"] == "pytest"
    assert payload["exit_code"] == 0
    assert "passed" in payload["output"]
    assert payload["truncated"] is False


def test_name_outside_catalog_rejected(tmp_path: Path) -> None:
    """T008, FR-003: names outside the catalog answer rejected with no exit_code/output."""

    _make_project(tmp_path)
    make_test, pytest_flag, spaces = asyncio.run(
        _call_tool(
            create_app(str(tmp_path)),
            [
                ("run_allowed", {"check": "make test"}),
                ("run_allowed", {"check": "pytest -x"}),
                ("run_allowed", {"check": "   "}),
            ],
        )
    )

    assert make_test == {
        "status": "rejected",
        "check": "make test",
        "message": UNKNOWN_CHECK_MESSAGE,
    }
    assert pytest_flag["status"] == "rejected"
    assert pytest_flag["check"] == "pytest -x"
    assert pytest_flag["message"] == UNKNOWN_CHECK_MESSAGE
    assert spaces["status"] == "rejected"
    for payload in (make_test, pytest_flag, spaces):
        assert "exit_code" not in payload
        assert "output" not in payload


def test_project_refusals_like_slice_001(tmp_path: Path) -> None:
    """Contract: ambiguous, outside_root and not_a_project reuse project resolution."""

    _make_two_projects(tmp_path)
    ambiguous, outside_root, not_project = asyncio.run(
        _call_tool(
            create_app(str(tmp_path)),
            [
                ("run_allowed", {"check": "pytest"}),
                ("run_allowed", {"check": "pytest", "project": "../.."}),
                ("run_allowed", {"check": "pytest", "project": "plain"}),
            ],
        )
    )
    assert ambiguous == {"ambiguous": True, "projects": ["alpha", "beta"]}
    assert outside_root == {"error": "outside_root"}
    assert not_project == {"error": "not_a_project"}


def test_checks_json_narrows_and_recovers(tmp_path: Path) -> None:
    """T010, FR-004, SC-004: .specify/checks.json disables pytest until the file is removed."""

    _make_project(tmp_path)
    _write(tmp_path / "test_ok.py", OK_TEST_PY)
    _write(tmp_path / ".specify" / "checks.json", '{"enabled": ["ruff check"]}')

    rejected = _run(tmp_path, {"check": "pytest"})
    assert rejected == {
        "status": "rejected",
        "check": "pytest",
        "message": NARROWED_MESSAGE,
    }

    allowed = _run(tmp_path, {"check": "ruff check"})
    assert allowed["status"] == "ok"

    (tmp_path / ".specify" / "checks.json").unlink()
    recovered = _run(tmp_path, {"check": "pytest"})
    assert recovered["status"] == "ok"
    assert recovered["exit_code"] == 0


def test_second_parallel_call_is_busy(tmp_path: Path) -> None:
    """T012, FR-005, SC-003: a second session's pytest call while one runs - busy.

    US3 frames the race as another session: one session starts a slow pytest
    run; while it holds the project lock, a second independent session asks
    for the same project and must get busy without starting a new run.
    """

    _make_project(tmp_path)
    _write(tmp_path / "test_slow.py", SLOW_TEST_PY)
    app = create_app(str(tmp_path))

    async def scenario() -> tuple[dict[str, Any], dict[str, Any]]:
        first_session = McpClient(app, "run-allowed-a")
        second_session = McpClient(app, "run-allowed-b")
        async with _app_lifespan(app):
            for client in (first_session, second_session):
                await client.initialize()
                await client.notify_initialized()
            running_task = asyncio.create_task(
                first_session.call_tool("run_allowed", {"check": "pytest"})
            )
            await asyncio.sleep(1.0)  # the first run has grabbed the project lock
            busy = _tool_payload(
                await second_session.call_tool("run_allowed", {"check": "pytest"})
            )
            running = _tool_payload(await running_task)
        return running, busy

    running, busy = asyncio.run(asyncio.wait_for(scenario(), timeout=30))

    assert running["status"] in ("ok", "failed")
    assert running["check"] == "pytest"
    assert running["exit_code"] == 0
    assert busy == {"status": "busy", "check": "pytest", "message": BUSY_MESSAGE}
