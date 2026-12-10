"""Integration tests (T009): next_tasks tool over HTTP against the real ASGI app.

Spec 004 / FR-001, FR-002, FR-003, FR-009 / SC-001, SC-004: the `next_tasks`
tool returns the queue of open tasks of a feature named explicitly or taken
from the project's current branch, through tools/call over streamable HTTP,
following the contract (specs/004-next-tasks/contracts/mcp.md). Project
refusals follow the shared project resolution of slice 001, like `story_pack`.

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

TASKS_MD = """# Tasks 004-pay

## Phase 1: Setup

- [x] T001 scaffold queue module
- [ ] T002 Implement queue in src/specserver/queue.py
- [ ] T003 [P] Unit test in tests/unit/test_queue.py

## Phase 2: Foundational

- [x] T004 [P] shared branch helpers in src/specserver/queue.py

## Phase 3: User Story 1 - Queue (Priority: P1)

- [ ] T005 [US1] register tool src/specserver/server.py
"""

DONE_TASKS_MD = """# Tasks 005-done

- [x] T001 scaffold queue module

## Phase 2: User Story 1 - Done (Priority: P1)

- [x] T002 [US1] everything is checked off
"""

SETUP_CHECKPOINT = {"id": "setup", "title": "Setup", "done": 1, "total": 3}
PAYLOAD_KEYS = {
    "project",
    "feature",
    "kind",
    "source",
    "branch",
    "checkpoint",
    "tasks",
    "parallel",
    "done",
    "message",
}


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

    async def list_tools(self) -> list[dict[str, Any]]:
        assert self.session_id is not None, "initialize() must run before tools/list"
        async with httpx.AsyncClient(transport=self._transport, base_url=BASE_URL) as client:
            response = await client.post(
                MCP_PATH,
                json=_rpc(3, "tools/list"),
                headers={
                    "Accept": "application/json, text/event-stream",
                    SESSION_HEADER: self.session_id,
                },
            )
        assert response.status_code == 200, response.text
        listing = _parse_body(response)
        return listing["result"]["tools"]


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


def _make_project(root: Path, name: str | None = None) -> None:
    """Feature 004-pay in `root` itself, or in project `name` when given."""
    base = root / name if name else root
    _write(base / "specs" / "004-pay" / "tasks.md", TASKS_MD)


def _set_branch(root: Path, head: str) -> None:
    """Write `.git/HEAD` of the project at `root` (a real directory project)."""
    _write(root / ".git" / "HEAD", head)


def _make_two_projects(root: Path) -> None:
    """Two projects: alpha with the feature, beta with an unrelated spec tree."""
    _make_project(root, "alpha")
    _write(root / "beta" / "specs" / "010-x" / "spec.md", "# 010-x\n")
    _write(root / "plain" / "readme.md", "# not a project\n")


def _make_branching_projects(root: Path) -> None:
    """Two projects: alpha without `.git/HEAD`, beta on branch `004-pay`."""
    _make_project(root, "alpha")
    _write(root / "beta" / "specs" / "004-pay" / "tasks.md", TASKS_MD)
    _set_branch(root / "beta", "ref: refs/heads/004-pay\n")


def _make_ambiguous_features(root: Path) -> None:
    """Single project with two feature directories sharing the number 004."""
    _make_project(root)
    _write(root / "specs" / "004-refund" / "tasks.md", "# Tasks 004-refund\n")


async def _call_tool(
    app: Any, calls: list[tuple[str, dict[str, Any]]], client_name: str = "next-tasks-test"
) -> list[dict[str, Any]]:
    """Run tools/call for each (name, arguments) pair in one MCP session."""
    client = McpClient(app, client_name)
    async with _app_lifespan(app):
        await client.initialize()
        await client.notify_initialized()
        payloads = [_tool_payload(await client.call_tool(name, args)) for name, args in calls]
    return payloads


def _queue(root: Path, arguments: dict[str, Any]) -> dict[str, Any]:
    return asyncio.run(_call_tool(create_app(str(root)), [("next_tasks", arguments)]))[0]


def test_tools_list_has_next_tasks(tmp_path: Path) -> None:
    """tools/list advertises next_tasks with optional feature and project args."""

    _make_project(tmp_path)

    async def scenario() -> dict[str, Any]:
        app = create_app(str(tmp_path))
        client = McpClient(app, "next-tasks-test")
        async with _app_lifespan(app):
            await client.initialize()
            await client.notify_initialized()
            tools = await client.list_tools()
        return next(t for t in tools if t["name"] == "next_tasks")

    tool = asyncio.run(scenario())
    schema = tool["inputSchema"]
    assert {"feature", "project"} <= set(schema.get("properties", {}))
    required = schema.get("required")
    if required is not None:
        assert not {"feature", "project"} & set(required)


def test_queue_by_feature_number_and_name(tmp_path: Path) -> None:
    """SC-001, SC-004: open setup tasks form the queue; story tasks stay out."""

    _make_project(tmp_path)
    by_number = _queue(tmp_path, {"feature": "004"})
    by_name = _queue(tmp_path, {"feature": "004-pay"})

    assert by_number == by_name
    assert set(by_number) == PAYLOAD_KEYS
    assert by_number["project"] == tmp_path.name
    assert by_number["feature"] == "004-pay"
    assert by_number["kind"] == "next_tasks"
    assert by_number["source"] == "name"
    assert by_number["branch"] == ""
    assert by_number["checkpoint"] == SETUP_CHECKPOINT
    assert by_number["tasks"] == [
        {
            "id": "T002",
            "text": "Implement queue in src/specserver/queue.py",
            "parallel": False,
            "file": "src/specserver/queue.py",
            "phase": "setup",
        }
    ]
    assert by_number["parallel"] == [
        {
            "id": "T003",
            "text": "Unit test in tests/unit/test_queue.py",
            "parallel": True,
            "file": "tests/unit/test_queue.py",
            "phase": "setup",
        }
    ]
    assert by_number["done"] is False
    assert by_number["message"] == ""
    assert "T004" not in json.dumps(by_number)  # foundational closed
    assert "T005" not in json.dumps(by_number)  # story tasks blocked by setup


def test_queue_by_branch(tmp_path: Path) -> None:
    """Empty and omitted feature both resolve the feature from `.git/HEAD`."""

    _make_project(tmp_path)
    _set_branch(tmp_path, "ref: refs/heads/004-pay\n")

    by_empty = _queue(tmp_path, {"feature": ""})
    by_omitted = _queue(tmp_path, {})

    assert by_empty == by_omitted
    assert by_empty["source"] == "branch"
    assert by_empty["branch"] == "004-pay"
    assert by_empty["feature"] == "004-pay"
    assert by_empty["kind"] == "next_tasks"
    assert by_empty["checkpoint"] == SETUP_CHECKPOINT
    assert [task["id"] for task in by_empty["tasks"]] == ["T002"]
    assert [task["id"] for task in by_empty["parallel"]] == ["T003"]


def test_whitespace_feature_enables_branch_mode(tmp_path: Path) -> None:
    """GAP-5, contract: `feature` of spaces falls back to the project branch."""

    _make_project(tmp_path)
    _set_branch(tmp_path, "ref: refs/heads/004-pay\n")
    by_spaces = _queue(tmp_path, {"feature": "   "})

    assert by_spaces["source"] == "branch"
    assert by_spaces["branch"] == "004-pay"
    assert by_spaces["feature"] == "004-pay"
    assert [task["id"] for task in by_spaces["tasks"]] == ["T002"]

    (tmp_path / ".git" / "HEAD").unlink()
    no_head = _queue(tmp_path, {"feature": "   "})

    assert no_head == {
        "error": "feature_required",
        "reason": "no_branch",
        "message": "назовите фичу: у проекта нет текущей ветки",
    }


def test_two_sessions_same_branch_same_queue(tmp_path: Path) -> None:
    """FR-009, US2 scenario 3: two sessions of one project get the same queue."""

    _make_project(tmp_path)
    _set_branch(tmp_path, "ref: refs/heads/004-pay\n")
    app = create_app(str(tmp_path))

    async def scenario() -> list[dict[str, Any]]:
        payloads = []
        async with _app_lifespan(app):
            for client_name in ("next-tasks-a", "next-tasks-b"):
                client = McpClient(app, client_name)
                await client.initialize()
                await client.notify_initialized()
                payloads.append(_tool_payload(await client.call_tool("next_tasks", {})))
        return payloads

    first, second = asyncio.run(scenario())
    assert first == second
    assert first["source"] == "branch"
    assert first["branch"] == "004-pay"
    assert [task["id"] for task in first["tasks"]] == ["T002"]


def test_all_done_answers_last_phase(tmp_path: Path) -> None:
    """Contract: with every task checked the queue is empty and done is true."""

    _write(tmp_path / "specs" / "005-done" / "tasks.md", DONE_TASKS_MD)
    payload = _queue(tmp_path, {"feature": "005"})

    assert payload["feature"] == "005-done"
    assert payload["tasks"] == []
    assert payload["parallel"] == []
    assert payload["done"] is True
    assert payload["checkpoint"] == {
        "id": "US1",
        "title": "User Story 1 - Done (Priority: P1)",
        "done": 1,
        "total": 1,
    }
    assert payload["message"] == "открытых задач нет; последняя пройденная фаза: US1"


def test_feature_required_no_branch(tmp_path: Path) -> None:
    """FR-002: a project without `.git/HEAD` asks to name the feature."""

    _make_project(tmp_path)
    payload = _queue(tmp_path, {"feature": ""})

    assert payload == {
        "error": "feature_required",
        "reason": "no_branch",
        "message": "назовите фичу: у проекта нет текущей ветки",
    }


def test_feature_required_branch_unreadable(tmp_path: Path) -> None:
    """FR-002: a detached HEAD (no `ref:` prefix) answers branch_unreadable."""

    _make_project(tmp_path)
    _set_branch(tmp_path, "abc123def456abc123def456abc123def456abcd\n")
    payload = _queue(tmp_path, {"feature": ""})

    assert payload == {
        "error": "feature_required",
        "reason": "branch_unreadable",
        "message": "назовите фичу: ветка проекта не читается",
    }


def test_feature_required_branch_not_feature(tmp_path: Path) -> None:
    """FR-002: branch `main` does not name a feature."""

    _make_project(tmp_path)
    _set_branch(tmp_path, "ref: refs/heads/main\n")
    payload = _queue(tmp_path, {"feature": ""})

    assert payload == {
        "error": "feature_required",
        "reason": "branch_not_feature",
        "message": "назовите фичу: ветка main не называет фичу",
    }


def test_not_found_feature(tmp_path: Path) -> None:
    """FR-003: an unknown feature number or a bad name answers not_found."""

    _make_project(tmp_path)
    unknown = _queue(tmp_path, {"feature": "999"})
    bad_name = _queue(tmp_path, {"feature": "004-payments"})
    bad_shape = _queue(tmp_path, {"feature": "../src"})

    for payload, name in ((unknown, "999"), (bad_name, "004-payments"), (bad_shape, "../src")):
        assert payload == {"error": "not_found", "message": f"фича не найдена: {name}"}


def test_ambiguous_feature_by_name_and_branch(tmp_path: Path) -> None:
    """FR-003: two directories with number 004 are ambiguous, exact name wins on branch."""

    _make_ambiguous_features(tmp_path)
    by_name = _queue(tmp_path, {"feature": "004"})
    _set_branch(tmp_path, "ref: refs/heads/004-other\n")
    by_branch = _queue(tmp_path, {"feature": ""})
    _set_branch(tmp_path, "ref: refs/heads/004-pay\n")
    by_exact_branch = _queue(tmp_path, {"feature": ""})
    by_exact_name = _queue(tmp_path, {"feature": "004-pay"})

    assert by_name == {"error": "ambiguous_feature", "features": ["004-pay", "004-refund"]}
    assert by_branch == {"error": "ambiguous_feature", "features": ["004-pay", "004-refund"]}
    assert by_exact_branch["feature"] == "004-pay"
    assert by_exact_branch["source"] == "branch"
    assert by_exact_branch["branch"] == "004-pay"
    assert by_exact_name["source"] == "name"
    assert by_exact_name["branch"] == ""


def test_project_refusals(tmp_path: Path) -> None:
    """Scenario: ambiguous, outside_root and not_a_project reuse project resolution."""

    _make_two_projects(tmp_path)
    ambiguous, outside_root, not_project = asyncio.run(
        _call_tool(
            create_app(str(tmp_path)),
            [
                ("next_tasks", {"feature": "004"}),
                ("next_tasks", {"feature": "004", "project": "../.."}),
                ("next_tasks", {"feature": "004", "project": "plain"}),
            ],
        )
    )
    assert ambiguous == {"ambiguous": True, "projects": ["alpha", "beta"]}
    assert outside_root == {"error": "outside_root"}
    assert not_project == {"error": "not_a_project"}


def test_explicit_project_picks_named_project(tmp_path: Path) -> None:
    """FR-001: with two projects, `project` scopes the queue to the named one."""

    _make_two_projects(tmp_path)
    payload = _queue(tmp_path, {"feature": "004", "project": "alpha"})

    assert payload["project"] == "alpha"
    assert payload["feature"] == "004-pay"
    assert payload["kind"] == "next_tasks"
    assert payload["checkpoint"] == SETUP_CHECKPOINT
    assert "beta" not in json.dumps(payload)


def test_branch_does_not_leak_between_projects(tmp_path: Path) -> None:
    """GAP-5, FR-009: an empty `feature` reads the branch of the chosen project only."""

    _make_branching_projects(tmp_path)
    from_alpha, from_beta = asyncio.run(
        _call_tool(
            create_app(str(tmp_path)),
            [
                ("next_tasks", {"feature": "", "project": "alpha"}),
                ("next_tasks", {"feature": "", "project": "beta"}),
            ],
        )
    )

    assert from_alpha == {
        "error": "feature_required",
        "reason": "no_branch",
        "message": "назовите фичу: у проекта нет текущей ветки",
    }
    assert from_beta["project"] == "beta"
    assert from_beta["source"] == "branch"
    assert from_beta["branch"] == "004-pay"
    assert from_beta["feature"] == "004-pay"
    assert from_beta["checkpoint"] == SETUP_CHECKPOINT
