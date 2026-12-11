"""Integration tests (007-call-log-config): one call-record line per tool call.

Spec 007: tools/call writes exactly one `specserver tool=...` line to stdout
after the call; the MCP response body is unchanged. GET /health writes no
call record. Modeled on the client harness in tests/integration/test_store_tools.py.
"""

from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

import httpx
import pytest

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

    def __init__(self, app: Any) -> None:
        self._transport = httpx.ASGITransport(app=app)
        self.session_id: str | None = None

    async def initialize(self) -> None:
        async with httpx.AsyncClient(transport=self._transport, base_url=BASE_URL) as client:
            response = await client.post(
                MCP_PATH,
                json={
                    "jsonrpc": "2.0",
                    "id": 1,
                    "method": "initialize",
                    "params": {
                        "protocolVersion": PROTOCOL_VERSION,
                        "capabilities": {},
                        "clientInfo": {"name": "call-log-test", "version": "0.0.1"},
                    },
                },
                headers={"Accept": "application/json, text/event-stream"},
            )
        assert response.status_code == 200, response.text
        self.session_id = response.headers.get(SESSION_HEADER)

    async def call_tool_raw(self, id_: int, name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        assert self.session_id is not None, "initialize() must run before tools/call"
        async with httpx.AsyncClient(transport=self._transport, base_url=BASE_URL) as client:
            response = await client.post(
                MCP_PATH,
                json={
                    "jsonrpc": "2.0",
                    "id": id_,
                    "method": "tools/call",
                    "params": {"name": name, "arguments": arguments},
                },
                headers={
                    "Accept": "application/json, text/event-stream",
                    SESSION_HEADER: self.session_id,
                },
            )
        assert response.status_code == 200, response.text
        return _parse_body(response)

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


def _record_lines(out: str) -> list[str]:
    return [line for line in out.splitlines() if line.startswith("specserver tool=")]


# ---------------------------------------------------------------------------
# T005 [US1]: the call record on stdout, the response body unchanged
# ---------------------------------------------------------------------------


def test_projects_call_logs_exactly_one_success_line(
    tmp_path: Any, capsys: pytest.CaptureFixture[str]
) -> None:
    """SC-001: one tools/call of `projects` — exactly one success line in stdout."""

    async def scenario() -> dict[str, Any]:
        app = create_app(str(tmp_path))
        client = McpClient(app)
        async with _app_lifespan(app):
            await client.initialize()
            return await client.call_tool("projects", {})

    result = asyncio.run(scenario())
    lines = _record_lines(capsys.readouterr().out)

    assert len(lines) == 1
    assert lines[0].startswith("specserver tool=projects status=success ")
    # FR-001: the MCP response body is unchanged (empty root is still ambiguous)
    assert _tool_payload(result) == {"ambiguous": True, "projects": []}


def test_project_init_invalid_slot_logs_error_body_unchanged(
    tmp_path: Any, capsys: pytest.CaptureFixture[str]
) -> None:
    """SC-002: `../escape` logs status=error; the response stays the invalid_slot refusal."""

    async def scenario() -> dict[str, Any]:
        app = create_app(str(tmp_path))
        client = McpClient(app)
        async with _app_lifespan(app):
            await client.initialize()
            return await client.call_tool("project_init", {"slot": "../escape"})

    result = asyncio.run(scenario())
    lines = _record_lines(capsys.readouterr().out)

    assert len(lines) == 1
    assert lines[0].startswith("specserver tool=project_init status=error ")
    assert json.loads(lines[0].split("args=", 1)[1]) == {"slot": "../escape"}
    # FR-001: the response body is still the contract refusal, unchanged
    assert _tool_payload(result)["error"] == "invalid_slot"


# ---------------------------------------------------------------------------
# gap-1 [FR-001/FR-005]: calls rejected before the tool function still record
# ---------------------------------------------------------------------------


def test_story_pack_missing_feature_logs_single_error_line(
    tmp_path: Any, capsys: pytest.CaptureFixture[str]
) -> None:
    """FR-005: `story_pack` with {} (missing required `feature`) is rejected
    before the tool function; exactly one error line, response is an error."""

    async def scenario() -> dict[str, Any]:
        app = create_app(str(tmp_path))
        client = McpClient(app)
        async with _app_lifespan(app):
            await client.initialize()
            return await client.call_tool("story_pack", {})

    result = asyncio.run(scenario())
    lines = _record_lines(capsys.readouterr().out)

    assert len(lines) == 1
    assert lines[0] == "specserver tool=story_pack status=error args={}"
    # FR-001: the caller still gets an error, not a silent success
    assert result["result"]["isError"] is True


def test_unknown_tool_logs_single_error_line(
    tmp_path: Any, capsys: pytest.CaptureFixture[str]
) -> None:
    """FR-005: an unknown tool name logs exactly one error line with the
    requested name; the response is still an error for the caller."""

    async def scenario() -> dict[str, Any]:
        app = create_app(str(tmp_path))
        client = McpClient(app)
        async with _app_lifespan(app):
            await client.initialize()
            return await client.call_tool("no_such_tool", {})

    result = asyncio.run(scenario())
    lines = _record_lines(capsys.readouterr().out)

    assert len(lines) == 1
    assert lines[0].startswith("specserver tool=no_such_tool status=error ")
    assert result["result"]["isError"] is True


def test_health_writes_no_call_record(
    tmp_path: Any, capsys: pytest.CaptureFixture[str]
) -> None:
    """FR-010: GET /health produces no `specserver tool=` line."""

    async def scenario() -> dict[str, Any]:
        app = create_app(str(tmp_path))
        async with _app_lifespan(app):
            transport = httpx.ASGITransport(app=app)
            async with httpx.AsyncClient(transport=transport, base_url=BASE_URL) as client:
                response = await client.get("/health")
            assert response.status_code == 200
            return response.json()

    asyncio.run(scenario())
    assert _record_lines(capsys.readouterr().out) == []
