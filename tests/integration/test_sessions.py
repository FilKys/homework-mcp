"""Integration tests (T007): concurrent MCP sessions over HTTP against the real ASGI app.

US1 / FR-001 / FR-002 / SC-001: two clients with distinct Mcp-Session-Id sessions
interact with the server simultaneously and their answers must not mix.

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

    async def call_projects(self, arguments: dict[str, Any]) -> dict[str, Any]:
        assert self.session_id is not None, "initialize() must run before tools/call"
        async with httpx.AsyncClient(transport=self._transport, base_url=BASE_URL) as client:
            response = await client.post(
                MCP_PATH,
                json=_rpc(2, "tools/call", {"name": "projects", "arguments": arguments}),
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
    """Extract the JSON payload produced by the `projects` tool from a tools/call result."""
    content = result["result"]["content"]
    assert isinstance(content, list) and content, result
    first = content[0]
    if first.get("type") == "text":
        return json.loads(first["text"])
    return first


def _make_project(root: Path, name: str, marker: str = "specs") -> Path:
    project = root / name
    (project / marker).mkdir(parents=True)
    return project


def test_two_sessions_concurrent_health(tmp_path: Path) -> None:
    """Scenario 1: two clients ask liveness simultaneously; each gets its own ok answer."""

    async def scenario() -> None:
        app = create_app(str(tmp_path))
        async with _app_lifespan(app):
            transport = httpx.ASGITransport(app=app)
            async with httpx.AsyncClient(transport=transport, base_url=BASE_URL) as client_a:
                async with httpx.AsyncClient(transport=transport, base_url=BASE_URL) as client_b:
                    health_a, health_b = await asyncio.gather(
                        client_a.get("/health"),
                        client_b.get("/health"),
                    )
        assert health_a.status_code == 200
        assert health_b.status_code == 200
        assert health_a.json() == {"status": "ok"}
        assert health_b.json() == {"status": "ok"}

    asyncio.run(scenario())


def test_two_sessions_do_not_mix(tmp_path: Path) -> None:
    """Scenarios 1+2 (MCP level): two sessions initialize concurrently; each resolves
    its own project by name and neither response contains the other's project."""

    _make_project(tmp_path, "alpha")
    _make_project(tmp_path, "beta")

    async def scenario() -> tuple[dict[str, Any], dict[str, Any]]:
        app = create_app(str(tmp_path))
        client_a = McpClient(app, "session-a")
        client_b = McpClient(app, "session-b")
        async with _app_lifespan(app):
            await asyncio.gather(client_a.initialize(), client_b.initialize())
            assert client_a.session_id is not None
            assert client_b.session_id is not None
            assert client_a.session_id != client_b.session_id

            await asyncio.gather(client_a.notify_initialized(), client_b.notify_initialized())

            # Distinct requests per session (FR-002): each resolves its own project.
            result_a, result_b = await asyncio.gather(
                client_a.call_projects({"project": "alpha"}),
                client_b.call_projects({"project": "beta"}),
            )
        return result_a, result_b

    result_a, result_b = asyncio.run(scenario())
    payload_a = _tool_payload(result_a)
    payload_b = _tool_payload(result_b)

    # Each answer belongs to the session that sent it (SC-001).
    assert payload_a == {"selected": "alpha", "projects": ["alpha"]}
    assert payload_b == {"selected": "beta", "projects": ["beta"]}

    # Cross-contamination check (FR-002): one session's response does not contain
    # the other's project name.
    assert "beta" not in json.dumps(result_a)
    assert "alpha" not in json.dumps(result_b)
