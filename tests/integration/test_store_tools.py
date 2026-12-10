"""Integration tests (T009 / T012 / T013): project_init and spec_import over HTTP.

Spec 006 (project-init-import): the store tools run through tools/call over
streamable HTTP at /mcp, against the real ASGI app via httpx.ASGITransport
(same harness as test_spec_search.py). The skeleton path is taken from the
SPECKIT_SKELETON env var and pointed at a tmp copy of the repo skeleton.
"""

from __future__ import annotations

import asyncio
import json
import shutil
import threading
from collections.abc import AsyncIterator, Iterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

import httpx
import pytest

import specserver.server as server_module
from specserver.server import SESSION_HEADER, create_app

PROTOCOL_VERSION = "2025-03-26"
BASE_URL = "http://127.0.0.1:8000"  # Host must carry a port (FastMCP rebinding protection)
MCP_PATH = "/mcp"
SKELETON_SRC = Path(__file__).resolve().parents[2] / "skeleton"


@pytest.fixture()
def skeleton_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Path]:
    """Point SPECKIT_SKELETON at a tmp copy of the repo skeleton."""
    skeleton_copy = tmp_path / "skeleton"
    shutil.copytree(SKELETON_SRC, skeleton_copy)
    monkeypatch.setenv("SPECKIT_SKELETON", str(skeleton_copy))
    yield tmp_path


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

    async def call_tool_raw(
        self, id_: int, name: str, arguments: dict[str, Any]
    ) -> dict[str, Any]:
        assert self.session_id is not None, "initialize() must run before tools/call"
        async with httpx.AsyncClient(transport=self._transport, base_url=BASE_URL) as client:
            response = await client.post(
                MCP_PATH,
                json=_rpc(id_, "tools/call", {"name": name, "arguments": arguments}),
                headers={
                    "Accept": "application/json, text/event-stream",
                    SESSION_HEADER: self.session_id,
                },
            )
        assert response.status_code == 200, response.text
        result = _parse_body(response)
        assert result["id"] == id_
        return result

    async def call_tool(self, name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        return await self.call_tool_raw(2, name, arguments)


def _tool_payload(result: dict[str, Any]) -> dict[str, Any]:
    """Extract the JSON payload produced by a tool from a tools/call result."""
    content = result["result"]["content"]
    assert isinstance(content, list) and content, result
    first = content[0]
    if first.get("type") == "text":
        return json.loads(first["text"])
    return first


def _client(app: Any) -> McpClient:
    return McpClient(app, "store-tools-test")


def _snapshot(root: Path) -> dict[str, str]:
    """Relative path -> content map of every file under root."""
    return {
        str(p.relative_to(root)): p.read_text(encoding="utf-8")
        for p in sorted(root.rglob("*"))
        if p.is_file()
    }


# ---------------------------------------------------------------------------
# T009 [US1]: project_init
# ---------------------------------------------------------------------------


def test_project_init_selects_slot_and_repeats(tmp_path: Path, skeleton_env: Path) -> None:
    """After init, `projects` selects the slot; a repeat init is already_initialized."""

    async def scenario() -> tuple[dict[str, Any], dict[str, Any], dict[str, Any], dict[str, Any]]:
        app = create_app(str(tmp_path))
        client = _client(app)
        async with _app_lifespan(app):
            await client.initialize()
            await client.notify_initialized()
            init = await client.call_tool("project_init", {"slot": "my-app"})
            projects = await client.call_tool("projects", {"project": "my-app"})
            repeat = await client.call_tool("project_init", {"slot": "my-app"})
            invalid = await client.call_tool("project_init", {"slot": "../escape"})
        return init, projects, repeat, invalid

    init, projects, repeat, invalid = asyncio.run(scenario())

    payload = _tool_payload(init)
    assert payload["selected"] == "my-app"
    assert payload["initialized"] is True
    assert ".specify/" in payload["written"]
    assert "specs/" in payload["written"]

    # SC-001: after init the slot is selectable via `projects`
    projects_payload = _tool_payload(projects)
    assert projects_payload == {"selected": "my-app", "projects": ["my-app"]}

    # skeleton files really on disk (SC-002 precondition)
    assert (tmp_path / "my-app" / ".specify").is_dir()
    assert (tmp_path / "my-app" / "specs").is_dir()
    assert (tmp_path / "my-app" / ".specify" / "memory" / "constitution.md").is_file()

    assert _tool_payload(repeat) == {"error": "already_initialized", "slot": "my-app"}
    assert _tool_payload(invalid)["error"] == "invalid_slot"
    # G1: the skeleton's specs/.gitkeep marker does not survive init.
    assert not (tmp_path / "my-app" / "specs" / ".gitkeep").is_file()


def test_project_init_parallel_same_slot_one_busy(
    tmp_path: Path, skeleton_env: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """SC-005: two concurrent inits of one slot — one success, the other busy.

    Deterministic: the first request is held inside init_slot (test double)
    until the second request has been answered with busy.
    """
    real_init = server_module.init_slot
    entered = threading.Event()
    release = threading.Event()

    def held_init(root: Any, name: str, skeleton: Path) -> Any:
        entered.set()
        assert release.wait(timeout=10), "test never released the held init"
        return real_init(root, name, skeleton)

    monkeypatch.setattr(server_module, "init_slot", held_init)

    async def scenario() -> list[dict[str, Any]]:
        app = create_app(str(tmp_path))
        client = _client(app)
        async with _app_lifespan(app):
            await client.initialize()
            await client.notify_initialized()
            first = asyncio.ensure_future(
                client.call_tool_raw(2, "project_init", {"slot": "my-app"})
            )
            # The first request now holds the slot lock inside held_init.
            await asyncio.to_thread(entered.wait, 10)
            second = await client.call_tool_raw(3, "project_init", {"slot": "my-app"})
            release.set()
            return [_tool_payload(await first), _tool_payload(second)]

    payloads = asyncio.run(scenario())
    errors = [p for p in payloads if p.get("error") == "busy"]
    successes = [p for p in payloads if "error" not in p]
    assert len(successes) == 1, payloads
    assert successes[0]["initialized"] is True
    assert len(errors) == 1, payloads


# ---------------------------------------------------------------------------
# T012 [US2]: spec_import
# ---------------------------------------------------------------------------


def _import_files() -> list[dict[str, str]]:
    return [
        {
            "path": "specs/001-demo/spec.md",
            "content": "# 001-demo\n\n## Requirements\n\nsearchword-one\n",
        },
        {"path": "specs/001-demo/plan.md", "content": "# Plan 001-demo\n"},
        {"path": ".specify/memory/constitution.md", "content": "# Constitution demo\n"},
    ]


def test_spec_import_then_search(tmp_path: Path, skeleton_env: Path) -> None:
    """SC-002: import writes the set, spec_search by "001" finds the feature."""

    async def scenario() -> tuple[dict[str, Any], dict[str, Any]]:
        app = create_app(str(tmp_path))
        client = _client(app)
        async with _app_lifespan(app):
            await client.initialize()
            await client.notify_initialized()
            imported = await client.call_tool(
                "spec_import", {"slot": "my-app", "files": _import_files()}
            )
            search = await client.call_tool(
                "spec_search", {"project": "my-app", "query": "001"}
            )
        return _tool_payload(imported), _tool_payload(search)

    imported, search = asyncio.run(scenario())

    assert imported["selected"] == "my-app"
    assert imported["initialized"] is True  # skeleton created from scratch
    assert "specs/001-demo/spec.md" in imported["written"]
    assert (tmp_path / "my-app" / "specs" / "001-demo" / "spec.md").is_file()
    assert (tmp_path / "my-app" / ".specify" / "memory" / "constitution.md").is_file()

    assert search["project"] == "my-app"
    assert search["hits"], search
    assert all(hit["feature"] == "001-demo" for hit in search["hits"])


def test_spec_import_invalid_path_leaves_no_files(tmp_path: Path, skeleton_env: Path) -> None:
    """SC-003: a refused set changes nothing on disk (fresh slot, no skeleton left)."""

    async def scenario() -> dict[str, Any]:
        app = create_app(str(tmp_path))
        client = _client(app)
        async with _app_lifespan(app):
            await client.initialize()
            await client.notify_initialized()
            return _tool_payload(
                await client.call_tool(
                    "spec_import",
                    {
                        "slot": "my-app",
                        "files": [{"path": "src/main.py", "content": "evil"}],
                    },
                )
            )

    payload = asyncio.run(scenario())
    assert payload["error"] == "invalid_path"
    assert payload["path"] == "src/main.py"  # G4: the refusal carries the set path
    assert not (tmp_path / "my-app").exists()


def test_spec_import_invalid_path_keeps_prior_state(tmp_path: Path, skeleton_env: Path) -> None:
    """SC-003: after init, a refused set leaves every existing file unchanged."""

    async def scenario() -> dict[str, Any]:
        app = create_app(str(tmp_path))
        client = _client(app)
        async with _app_lifespan(app):
            await client.initialize()
            await client.notify_initialized()
            init_ok = await client.call_tool("project_init", {"slot": "my-app"})
            assert "error" not in _tool_payload(init_ok)
            before = _snapshot(tmp_path / "my-app")
            refused = await client.call_tool(
                "spec_import",
                {
                    "slot": "my-app",
                    "files": [
                        {"path": "src/main.py", "content": "evil"},
                        {"path": "specs/001-demo/spec.md", "content": "# x"},
                    ],
                },
            )
            after = _snapshot(tmp_path / "my-app")
        return _tool_payload(refused), before, after

    payload, before, after = asyncio.run(scenario())
    assert payload["error"] == "invalid_path"
    assert payload["path"] == "src/main.py"  # G4: the refusal carries the set path
    assert after == before


def test_spec_import_empty_files(tmp_path: Path, skeleton_env: Path) -> None:
    """An empty file set is refused with empty_files before any write."""

    async def scenario() -> dict[str, Any]:
        app = create_app(str(tmp_path))
        client = _client(app)
        async with _app_lifespan(app):
            await client.initialize()
            await client.notify_initialized()
            return _tool_payload(
                await client.call_tool("spec_import", {"slot": "my-app", "files": []})
            )

    payload = asyncio.run(scenario())
    assert payload["error"] == "empty_files"
    assert not (tmp_path / "my-app").exists()


def test_spec_import_parallel_same_slot_one_busy(
    tmp_path: Path, skeleton_env: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """SC-005: two concurrent imports of one slot — one success, the other busy.

    Deterministic: the first request is held inside import_files (test double)
    until the second request has been answered with busy.
    """
    real_import = server_module.import_files
    entered = threading.Event()
    release = threading.Event()

    def held_import(root: Any, name: str, files: Any, skeleton: Path) -> Any:
        entered.set()
        assert release.wait(timeout=10), "test never released the held import"
        return real_import(root, name, files, skeleton)

    monkeypatch.setattr(server_module, "import_files", held_import)

    async def scenario() -> list[dict[str, Any]]:
        app = create_app(str(tmp_path))
        client = _client(app)
        async with _app_lifespan(app):
            await client.initialize()
            await client.notify_initialized()
            first = asyncio.ensure_future(
                client.call_tool_raw(2, "spec_import", {"slot": "my-app", "files": _import_files()})
            )
            # The first request now holds the slot lock inside held_import.
            await asyncio.to_thread(entered.wait, 10)
            second = await client.call_tool_raw(
                3,
                "spec_import",
                {
                    "slot": "my-app",
                    "files": [{"path": "specs/002-other/spec.md", "content": "# 002-other\n"}],
                },
            )
            release.set()
            return [_tool_payload(await first), _tool_payload(second)]

    payloads = asyncio.run(scenario())
    errors = [p for p in payloads if p.get("error") == "busy"]
    successes = [p for p in payloads if "error" not in p]
    assert len(successes) == 1, payloads
    assert len(errors) == 1, payloads


# ---------------------------------------------------------------------------
# G4 / G5 / G6: refusal payloads carry path; skeleton into unmarked dir; newline slots
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("label", "files", "error", "path"),
    [
        (
            "duplicate_path",
            [
                {"path": "specs/001-demo/spec.md", "content": "# a"},
                {"path": "specs/001-demo/spec.md", "content": "# b"},
            ],
            "duplicate_path",
            "specs/001-demo/spec.md",
        ),
        (
            "too_large",
            [{"path": "specs/big.md", "content": "x" * 2_097_153}],
            "too_large",
            "specs/big.md",
        ),
    ],
)
def test_spec_import_refusal_carries_path(
    tmp_path: Path,
    skeleton_env: Path,
    label: str,
    files: list[dict[str, str]],
    error: str,
    path: str,
) -> None:
    """G4: duplicate_path/too_large refusals over /mcp carry the offending path."""

    async def scenario() -> dict[str, Any]:
        app = create_app(str(tmp_path))
        client = _client(app)
        async with _app_lifespan(app):
            await client.initialize()
            await client.notify_initialized()
            return _tool_payload(
                await client.call_tool("spec_import", {"slot": "my-app", "files": files})
            )

    payload = asyncio.run(scenario())
    assert payload["error"] == error
    assert payload["path"] == path
    assert not (tmp_path / "my-app").exists()


def test_spec_import_into_unmarked_dir_lays_skeleton(
    tmp_path: Path, skeleton_env: Path
) -> None:
    """G5: an existing slot dir without markers gets the skeleton plus the set."""

    async def scenario() -> dict[str, Any]:
        slot = tmp_path / "my-app"
        slot.mkdir()
        (slot / "README.md").write_text("stray file", encoding="utf-8")
        app = create_app(str(tmp_path))
        client = _client(app)
        async with _app_lifespan(app):
            await client.initialize()
            await client.notify_initialized()
            return _tool_payload(
                await client.call_tool(
                    "spec_import",
                    {"slot": "my-app", "files": _import_files()},
                )
            )

    payload = asyncio.run(scenario())
    assert payload["selected"] == "my-app"
    assert payload["initialized"] is True
    assert "specs/001-demo/spec.md" in payload["written"]
    slot = tmp_path / "my-app"
    assert (slot / ".specify" / "memory" / "constitution.md").is_file()
    assert (slot / "specs" / "001-demo" / "spec.md").is_file()
    assert (slot / "README.md").read_text(encoding="utf-8") == "stray file"


@pytest.mark.parametrize("slot", ["my-app\n", "..\n"])
def test_store_tools_slot_with_newline_invalid(
    tmp_path: Path, skeleton_env: Path, slot: str
) -> None:
    """G6: slot names with a trailing newline are invalid_slot over /mcp."""

    async def scenario() -> tuple[dict[str, Any], dict[str, Any]]:
        app = create_app(str(tmp_path))
        client = _client(app)
        async with _app_lifespan(app):
            await client.initialize()
            await client.notify_initialized()
            init = await client.call_tool("project_init", {"slot": slot})
            imported = await client.call_tool(
                "spec_import",
                {"slot": slot, "files": [{"path": "specs/a.md", "content": "# a"}]},
            )
        return _tool_payload(init), _tool_payload(imported)

    init_payload, import_payload = asyncio.run(scenario())
    assert init_payload["error"] == "invalid_slot"
    assert import_payload["error"] == "invalid_slot"


# ---------------------------------------------------------------------------
# T013 [US3]: manual files on disk are visible to spec_search
# ---------------------------------------------------------------------------


def test_manual_spec_visible_to_search_without_import(
    tmp_path: Path, skeleton_env: Path
) -> None:
    """SC-004: a spec written by hand into an initialized slot is found by search."""

    async def scenario() -> tuple[dict[str, Any], dict[str, Any]]:
        app = create_app(str(tmp_path))
        client = _client(app)
        async with _app_lifespan(app):
            await client.initialize()
            await client.notify_initialized()
            init = await client.call_tool("project_init", {"slot": "my-app"})
            assert "error" not in _tool_payload(init)
            spec = tmp_path / "my-app" / "specs" / "002-pay" / "spec.md"
            spec.parent.mkdir(parents=True, exist_ok=True)
            spec.write_text(
                "# 002-pay\n\n## Requirements\n\nhandwritten requirement line\n",
                encoding="utf-8",
            )
            search = await client.call_tool(
                "spec_search", {"project": "my-app", "query": "002"}
            )
        return _tool_payload(init), _tool_payload(search)

    init, search = asyncio.run(scenario())

    assert init["initialized"] is True
    assert search["project"] == "my-app"
    assert search["hits"], search
    assert all(hit["feature"] == "002-pay" for hit in search["hits"])
    assert any(hit["path"] == "specs/002-pay/spec.md" for hit in search["hits"])
    # spec_import was never called in this scenario; the file on disk is the manual one.
    spec = tmp_path / "my-app" / "specs" / "002-pay" / "spec.md"
    assert "handwritten requirement line" in spec.read_text(encoding="utf-8")
