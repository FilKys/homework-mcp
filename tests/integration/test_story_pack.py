"""Integration tests (T011): story_pack tool over HTTP against the real ASGI app.

Spec 003 / FR-001, FR-002, FR-003, FR-008 / SC-003, SC-004: the `story_pack`
tool returns a feature outline or one story/requirement/criterion/task pack
through tools/call over streamable HTTP, following the updated contract
(specs/003-story-pack/contracts/mcp.md). Project refusals follow the shared
project resolution of slice 001 (FR-006, FR-007, FR-010).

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

SPEC_MD = """# 001-demo

## Requirements

- **FR-001**: single login flow, involves US1
- **FR-002**: profile page render, involves US2
- **FR-003**: audit log entry on every login

## Success Criteria

- **SC-001**: login works in one call, involves US1
- **SC-002**: profile renders fast, involves US2
- **SC-003**: every login leaves an audit trail

## User Scenarios & Testing

### User Story 1 - Login (Priority: P1)

The login story covers the core flow of the feature.

**Why this priority**: core flow, covers SC-001

**Independent Test**: can login alone, covers FR-001

**Acceptance Scenarios**:

1. **Given** a registered user **When** they log in **Then** they see the profile page

### User Story 2 - Profile (Priority: P2)

**Why this priority**: next step, covers SC-002

**Independent Test**: can open profile alone, covers FR-002

**Acceptance Scenarios**:

1. **Given** a logged-in user **When** they open the profile **Then** the avatar shows

### Edge Cases

- wrong password shows an error [US1]
- rate limits protect the service
"""

TASKS_MD = """# Tasks 001-demo

- [x] T001 [US1] scaffold project
- [ ] T002 add profile page [US2]
- [x] T003 [US1] wire login handler src/app/login.py
- [ ] T004 audit log table
"""

STORY_BODY_KEYS = {
    "id",
    "title",
    "priority",
    "description",
    "why",
    "independent_test",
    "scenarios",
    "edge_cases",
    "requirements",
    "success_criteria",
    "tasks",
    "missing_refs",
}
TASK_ROW_KEYS = {"id", "done", "parallel", "file", "stories", "text"}
RELATED_STORIES_LIMIT = 20
US1_REQUIREMENT = {"id": "FR-001", "text": "single login flow, involves US1"}
US1_CRITERION = {"id": "SC-001", "text": "login works in one call, involves US1"}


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
                data = line[len("data:"):].strip()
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


def _make_project(root: Path, name: str | None = None) -> None:
    """Feature 001-demo in `root` itself, or in project `name` when given."""
    base = root / name if name else root
    _write(base / "specs" / "001-demo" / "spec.md", SPEC_MD)
    _write(base / "specs" / "001-demo" / "tasks.md", TASKS_MD)


def _make_fixture(root: Path) -> None:
    """Single project (the root itself) so a plain story_pack call resolves."""
    _make_project(root)


def _make_two_projects(root: Path) -> None:
    """Two projects: alpha with the feature, beta with an unrelated spec tree."""
    _make_project(root, "alpha")
    _write(root / "beta" / "specs" / "010-x" / "spec.md", "# 010-x\n")
    _write(root / "plain" / "readme.md", "# not a project\n")


def _make_ambiguous_features(root: Path) -> None:
    """Single project with two feature directories sharing the number 005."""
    _make_fixture(root)
    _write(root / "specs" / "005-a" / "spec.md", "# 005-a\n")
    _write(root / "specs" / "005-b" / "spec.md", "# 005-b\n")


def _make_many_stories(root: Path, count: int) -> None:
    """Single project whose 001-demo feature holds stories US1..US(count)."""
    stories = []
    for n in range(1, count + 1):
        stories.append(
            f"### User Story {n} - Story {n} (Priority: P1)\n\n"
            f"Story {n} description.\n\n"
            f"**Why this priority**: why {n}\n\n"
            f"**Independent Test**: test {n}\n\n"
            "**Acceptance Scenarios**:\n\n"
            f"1. **Given** given {n} **When** when {n} **Then** then {n}\n"
        )
    spec = "# 001-demo\n\n## User Scenarios & Testing\n\n" + "\n".join(stories)
    task_labels = " ".join(f"[US{n}]" for n in range(1, count + 1))
    tasks = f"# Tasks 001-demo\n\n- [ ] T001 {task_labels} touches every story\n"
    _write(root / "specs" / "001-demo" / "spec.md", spec)
    _write(root / "specs" / "001-demo" / "tasks.md", tasks)


async def _call_pack(app: Any, calls: list[tuple[str, dict[str, Any]]]) -> list[dict[str, Any]]:
    """Run tools/call for each (name, arguments) pair in one MCP session."""
    client = McpClient(app, "story-pack-test")
    async with _app_lifespan(app):
        await client.initialize()
        await client.notify_initialized()
        payloads = [_tool_payload(await client.call_tool(name, args)) for name, args in calls]
    return payloads


def _pack(root: Path, arguments: dict[str, Any]) -> dict[str, Any]:
    return asyncio.run(_call_pack(create_app(str(root)), [("story_pack", arguments)]))[0]


def test_tools_list_has_story_pack(tmp_path: Path) -> None:
    """tools/list advertises story_pack with feature required and five optional args."""

    _make_fixture(tmp_path)

    async def scenario() -> dict[str, Any]:
        app = create_app(str(tmp_path))
        client = McpClient(app, "story-pack-test")
        async with _app_lifespan(app):
            await client.initialize()
            await client.notify_initialized()
            assert client.session_id is not None
            async with httpx.AsyncClient(
                transport=client._transport, base_url=BASE_URL
            ) as http:
                response = await http.post(
                    MCP_PATH,
                    json=_rpc(3, "tools/list"),
                    headers={
                        "Accept": "application/json, text/event-stream",
                        SESSION_HEADER: client.session_id,
                    },
                )
        assert response.status_code == 200, response.text
        listing = _parse_body(response)
        return next(t for t in listing["result"]["tools"] if t["name"] == "story_pack")

    tool = asyncio.run(scenario())
    schema = tool["inputSchema"]
    assert {"feature", "story", "requirement", "criterion", "task", "project"} <= set(
        schema.get("properties", {})
    )
    required = schema.get("required")
    if required is not None:
        assert "feature" in required
        assert not {"story", "requirement", "criterion", "task", "project"} & set(required)


def test_outline_by_feature_number_and_name(tmp_path: Path) -> None:
    """Scenario 1: feature-only call returns the outline by number and by name."""

    _make_fixture(tmp_path)
    by_number = _pack(tmp_path, {"feature": "001"})
    by_name = _pack(tmp_path, {"feature": "001-demo"})

    assert by_number == by_name
    assert by_number["project"] == tmp_path.name
    assert by_number["feature"] == "001-demo"
    assert by_number["kind"] == "outline"
    assert by_number["stories"] == [
        {"id": "US1", "title": "Login", "priority": "P1"},
        {"id": "US2", "title": "Profile", "priority": "P2"},
    ]
    assert [item["id"] for item in by_number["requirements"]] == ["FR-001", "FR-002", "FR-003"]
    assert [item["id"] for item in by_number["success_criteria"]] == [
        "SC-001",
        "SC-002",
        "SC-003",
    ]
    assert by_number["open_tasks"] == 2
    assert by_number["open_questions"] == []
    assert by_number["truncated"] is False


def test_story_pack_us1(tmp_path: Path) -> None:
    """Scenario 2: the US1 pack nests the story body under `story` with all fields."""

    _make_fixture(tmp_path)
    payload = _pack(tmp_path, {"feature": "001", "story": "US1"})

    assert set(payload) == {"project", "feature", "kind", "story"}
    assert payload["project"] == tmp_path.name
    assert payload["feature"] == "001-demo"
    assert payload["kind"] == "story"
    story = payload["story"]
    assert set(story) == STORY_BODY_KEYS
    assert "truncated" not in story
    assert story["id"] == "US1"
    assert story["title"] == "Login"
    assert story["priority"] == "P1"
    assert story["description"] == "The login story covers the core flow of the feature."
    assert story["why"] == "core flow, covers SC-001"
    assert story["independent_test"] == "can login alone, covers FR-001"
    assert story["scenarios"] == [
        {
            "given": "a registered user",
            "when": "they log in",
            "then": "they see the profile page",
        }
    ]
    assert story["edge_cases"] == [
        "wrong password shows an error [US1]",
        "rate limits protect the service",
    ]
    assert story["requirements"] == [US1_REQUIREMENT]
    assert story["success_criteria"] == [US1_CRITERION]
    assert {task["id"] for task in story["tasks"]} == {"T001", "T003"}
    assert story["missing_refs"] == []


def test_story_pack_us2_scopes_to_its_own_story(tmp_path: Path) -> None:
    """SC-002: the US2 pack carries zero scenarios and tasks of another story."""

    _make_fixture(tmp_path)
    payload = _pack(tmp_path, {"feature": "001", "story": "US2"})

    story = payload["story"]
    assert story["id"] == "US2"
    assert story["scenarios"] == [
        {
            "given": "a logged-in user",
            "when": "they open the profile",
            "then": "the avatar shows",
        }
    ]
    assert story["edge_cases"] == ["rate limits protect the service"]
    assert {task["id"] for task in story["tasks"]} == {"T002"}


def test_task_line_has_exactly_six_fields(tmp_path: Path) -> None:
    """FR-006: every task row carries id, done, parallel, file, stories, text."""

    _make_fixture(tmp_path)
    payload = _pack(tmp_path, {"feature": "001", "task": "T003"})

    row = payload["task"]
    assert set(row) == TASK_ROW_KEYS
    assert row == {
        "id": "T003",
        "done": True,
        "parallel": False,
        "file": "src/app/login.py",
        "stories": ["US1"],
        "text": "wire login handler src/app/login.py",
    }


def test_task_pack_t003(tmp_path: Path) -> None:
    """Scenario 3 (SC-003): the T003 pack is a task with only US1 as related story."""

    _make_fixture(tmp_path)
    payload = _pack(tmp_path, {"feature": "001", "task": "T003"})

    assert set(payload) == {
        "project",
        "feature",
        "kind",
        "task",
        "requirements",
        "success_criteria",
        "missing_refs",
        "related_stories",
        "truncated",
    }
    assert payload["project"] == tmp_path.name
    assert payload["feature"] == "001-demo"
    assert payload["kind"] == "task"
    assert payload["requirements"] == []
    assert payload["success_criteria"] == []
    assert payload["missing_refs"] == []
    assert payload["truncated"] is False
    related = payload["related_stories"]
    assert [story["id"] for story in related] == ["US1"]
    assert set(related[0]) == STORY_BODY_KEYS


def test_task_selected_over_story_at_mcp_level(tmp_path: Path) -> None:
    """Priority: with task and story both given, the task pack wins and `story` is ignored."""

    _make_fixture(tmp_path)
    task_pack = _pack(tmp_path, {"feature": "001", "story": "US2", "task": "T003"})
    story_pack = _pack(tmp_path, {"feature": "001", "story": "US2", "requirement": "FR-001"})

    assert task_pack["kind"] == "task"
    assert task_pack["task"]["id"] == "T003"
    assert [story["id"] for story in task_pack["related_stories"]] == ["US1"]

    assert story_pack["kind"] == "story"
    assert story_pack["story"]["id"] == "US2"


def test_requirement_pack(tmp_path: Path) -> None:
    """Scenario 4: the FR-001 pack is a requirement with related story bodies."""

    _make_fixture(tmp_path)
    payload = _pack(tmp_path, {"feature": "001", "requirement": "FR-001"})

    assert set(payload) == {"project", "feature", "kind", "item", "related_stories", "truncated"}
    assert payload["kind"] == "requirement"
    assert payload["truncated"] is False
    assert set(payload["item"]) == {"id", "text"}
    assert payload["item"] == US1_REQUIREMENT
    related = payload["related_stories"]
    assert [story["id"] for story in related] == ["US1"]
    assert set(related[0]) == STORY_BODY_KEYS
    assert related[0]["scenarios"] != []


def test_criterion_pack(tmp_path: Path) -> None:
    """Scenario 5: the SC-002 pack is a success criterion with a related story."""

    _make_fixture(tmp_path)
    payload = _pack(tmp_path, {"feature": "001", "criterion": "SC-002"})

    assert payload["kind"] == "success_criterion"
    assert payload["item"] == {"id": "SC-002", "text": "profile renders fast, involves US2"}
    assert [story["id"] for story in payload["related_stories"]] == ["US2"]


def test_not_found_refs(tmp_path: Path) -> None:
    """Scenario 6: unknown story, task and feature ids all answer not_found."""

    _make_fixture(tmp_path)
    unknown_story = _pack(tmp_path, {"feature": "001", "story": "US9"})
    unknown_task = _pack(tmp_path, {"feature": "001", "task": "T999"})
    unknown_feature = _pack(tmp_path, {"feature": "999"})

    assert unknown_story["error"] == "not_found"
    assert unknown_task["error"] == "not_found"
    assert unknown_feature["error"] == "not_found"


def test_invalid_refs_for_every_selector(tmp_path: Path) -> None:
    """Scenario 7: malformed story, requirement and criterion ids answer invalid_ref."""

    _make_fixture(tmp_path)
    bad_story = _pack(tmp_path, {"feature": "001", "story": "X1"})
    bad_requirement = _pack(tmp_path, {"feature": "001", "requirement": "X1"})
    bad_criterion = _pack(tmp_path, {"feature": "001", "criterion": "Y2"})

    for payload, ref in ((bad_story, "X1"), (bad_requirement, "X1"), (bad_criterion, "Y2")):
        assert payload["error"] == "invalid_ref"
        assert ref in payload["message"]


def test_bad_feature_shapes_and_ambiguous_number(tmp_path: Path) -> None:
    """FR-001: feature outside the accepted shapes is not_found; number 005 twice is ambiguous."""

    _make_ambiguous_features(tmp_path)
    escape = _pack(tmp_path, {"feature": "../src"})
    empty = _pack(tmp_path, {"feature": ""})
    ambiguous = _pack(tmp_path, {"feature": "005"})

    assert escape["error"] == "not_found"
    assert empty["error"] == "not_found"
    assert ambiguous == {"error": "ambiguous_feature", "features": ["005-a", "005-b"]}


def test_project_refusals(tmp_path: Path) -> None:
    """Scenario 8: ambiguous, outside_root and not_a_project reuse project resolution."""

    _make_two_projects(tmp_path)
    ambiguous, escape, not_project = asyncio.run(
        _call_pack(
            create_app(str(tmp_path)),
            [
                ("story_pack", {"feature": "001"}),
                ("story_pack", {"feature": "001", "project": "../.."}),
                ("story_pack", {"feature": "001", "project": "plain"}),
            ],
        )
    )
    assert ambiguous == {"ambiguous": True, "projects": ["alpha", "beta"]}
    assert escape == {"error": "outside_root"}
    assert not_project == {"error": "not_a_project"}


def test_empty_root_answers_no_projects(tmp_path: Path) -> None:
    """Contract: an empty work root without `project` answers ambiguous with no candidates."""

    payload = _pack(tmp_path, {"feature": "001"})

    assert payload == {"ambiguous": True, "projects": []}


def test_explicit_project_picks_named_project(tmp_path: Path) -> None:
    """Scenario 9: with two projects, `project` scopes the pack to the named one."""

    _make_two_projects(tmp_path)
    payload = _pack(tmp_path, {"feature": "001", "project": "alpha"})

    assert payload["project"] == "alpha"
    assert payload["feature"] == "001-demo"
    assert payload["kind"] == "outline"
    assert "beta" not in json.dumps(payload)


def test_story_pack_is_one_call_complete(tmp_path: Path) -> None:
    """Scenario 10 (SC-004): one story-pack call returns scenarios, tasks and requirements."""

    _make_fixture(tmp_path)
    payload = _pack(tmp_path, {"feature": "001", "story": "US1"})

    story = payload["story"]
    assert story["scenarios"] == [
        {
            "given": "a registered user",
            "when": "they log in",
            "then": "they see the profile page",
        }
    ]
    assert {task["id"] for task in story["tasks"]} == {"T001", "T003"}
    assert story["requirements"] == [US1_REQUIREMENT]


def test_too_long_identifiers_answer_invalid_ref(tmp_path: Path) -> None:
    """Contract rule 2: 1-9 digits max in identifiers; longer answers invalid_ref, not isError."""

    _make_fixture(tmp_path)
    app = create_app(str(tmp_path))
    long_story, long_task = "US" + "1" * 4301, "T" + "9" * 4301
    packs = asyncio.run(
        _call_pack(
            app,
            [
                ("story_pack", {"feature": "001", "story": long_story}),
                ("story_pack", {"feature": "001", "task": long_task}),
            ],
        )
    )

    for payload, ref in ((packs[0], long_story), (packs[1], long_task)):
        assert payload["error"] == "invalid_ref"
        assert ref in payload["message"]


def test_related_stories_capped_at_twenty_with_truncated(tmp_path: Path) -> None:
    """Contract rule 1: a task pack tags 25 stories but keeps 20 and answers truncated: true."""

    _make_many_stories(tmp_path, 25)
    payload = _pack(tmp_path, {"feature": "001", "task": "T001"})

    related = payload["related_stories"]
    assert len(related) == RELATED_STORIES_LIMIT
    assert payload["truncated"] is True
    expected = [f"US{n}" for n in range(1, RELATED_STORIES_LIMIT + 1)]
    assert [story["id"] for story in related] == expected
    assert all(set(story) == STORY_BODY_KEYS for story in related)
    assert all("truncated" not in story for story in related)


def test_outline_survives_hundred_k_task_line(tmp_path: Path) -> None:
    """Robustness: a ~100k-char task line without a file extension cannot hang the call."""

    _make_fixture(tmp_path)
    tasks_md = (
        "# Tasks 001-demo\n\n"
        "- [ ] T001 " + "a" * 100_000 + "\n"
    )
    _write(tmp_path / "specs" / "001-demo" / "tasks.md", tasks_md)
    app = create_app(str(tmp_path))

    async def scenario() -> dict[str, Any]:
        return await asyncio.wait_for(
            _call_pack(app, [("story_pack", {"feature": "001"})]), timeout=5
        )

    (payload,) = asyncio.run(scenario())
    assert payload["kind"] == "outline"
