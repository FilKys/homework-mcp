"""Integration tests (T011): spec_search tool over HTTP against the real ASGI app.

US1 (spec 002) / FR-001 / FR-005: the `spec_search` tool searches Spec Kit
documents of the resolved project through tools/call over streamable HTTP.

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

# Distinctive words: one present only in alpha's 002-pay spec, one only in beta.
PAY_WORD = "qwartzpay"
BETA_WORD = "betuloneword"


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


def _make_fixture(root: Path) -> None:
    """Two projects: alpha with a full Spec Kit tree, beta with a distinctive word."""
    _write(root / "alpha" / "specs" / "001-login" / "spec.md", "# 001-login\n\nfirst line\n")
    _write(root / "alpha" / "specs" / "001-login" / "plan.md", "# Plan 001-login\n")
    _write(root / "alpha" / "specs" / "001-login" / "tasks.md", "# Tasks 001-login\n")
    _write(root / "alpha" / "specs" / "001-login" / "contracts" / "api.md", "# API\n")
    _write(
        root / "alpha" / "specs" / "001-login" / "checklists" / "requirements.md", "# Checklist\n"
    )
    pay_spec = "# 002-pay\n\n## Requirements\n\nplain requirement line\n\n"
    pay_line = f"- **FR-1**: uses {PAY_WORD}\n"
    _write(root / "alpha" / "specs" / "002-pay" / "spec.md", pay_spec + pay_line)
    _write(root / "alpha" / "specs" / "002-pay" / "plan.md", "# Plan 002-pay\n")
    _write(root / "alpha" / "specs" / "002-pay" / "tasks.md", "# Tasks 002-pay\n")
    _write(root / "alpha" / ".specify" / "memory" / "constitution.md", "# Constitution\n")
    _write(root / "beta" / "specs" / "010-x" / "spec.md", f"# 010-x\n\n{BETA_WORD} lives here\n")


def _client(app: Any) -> McpClient:
    return McpClient(app, "spec-search-test")


def test_spec_search_by_feature_number(tmp_path: Path) -> None:
    """Scenario 1: query "001" returns only 001-login documents of alpha."""

    _make_fixture(tmp_path)

    async def scenario() -> dict[str, Any]:
        app = create_app(str(tmp_path))
        client = _client(app)
        async with _app_lifespan(app):
            await client.initialize()
            await client.notify_initialized()
            result = await client.call_tool(
                "spec_search", {"project": "alpha", "query": "001"}
            )
        return _tool_payload(result)

    payload = asyncio.run(scenario())
    assert payload["project"] == "alpha"
    assert payload["limit"] == 20
    assert payload["truncated"] is False
    assert payload["hits"], payload
    assert all(hit["feature"] == "001-login" for hit in payload["hits"])
    assert all(hit["path"].startswith("specs/001-login/") for hit in payload["hits"])
    assert "002-pay" not in json.dumps(payload)


def test_spec_search_by_words(tmp_path: Path) -> None:
    """Scenario 2: a word search hits one line under its heading; beta word never leaks."""

    _make_fixture(tmp_path)

    async def scenario() -> dict[str, Any]:
        app = create_app(str(tmp_path))
        client = _client(app)
        async with _app_lifespan(app):
            await client.initialize()
            await client.notify_initialized()
            result = await client.call_tool(
                "spec_search", {"project": "alpha", "query": PAY_WORD}
            )
        return _tool_payload(result)

    payload = asyncio.run(scenario())
    assert len(payload["hits"]) == 1, payload
    hit = payload["hits"][0]
    assert hit["path"] == "specs/002-pay/spec.md"
    assert hit["heading"] == "Requirements"
    assert hit["line"] == 7
    assert PAY_WORD in hit["fragment"]
    assert hit["kind"] == "spec"
    assert hit["open_question"] is False
    assert BETA_WORD not in json.dumps(payload)


def test_spec_search_open_questions(tmp_path: Path) -> None:
    """Scenario 3: kind=open_questions without query returns only marker lines."""

    _make_fixture(tmp_path)
    spec = tmp_path / "alpha" / "specs" / "002-pay" / "spec.md"
    spec.write_text(
        "# 002-pay\n\n- **FR-1**: plain requirement\n"
        "- **FR-2**: [NEEDS CLARIFICATION] which auth?\n",
        encoding="utf-8",
    )

    async def scenario() -> dict[str, Any]:
        app = create_app(str(tmp_path))
        client = _client(app)
        async with _app_lifespan(app):
            await client.initialize()
            await client.notify_initialized()
            result = await client.call_tool(
                "spec_search", {"project": "alpha", "kind": "open_questions"}
            )
        return _tool_payload(result)

    payload = asyncio.run(scenario())
    assert payload["hits"], payload
    assert all(hit["open_question"] is True for hit in payload["hits"])
    assert all("[NEEDS CLARIFICATION]" in hit["fragment"] for hit in payload["hits"])
    assert "plain requirement" not in json.dumps(payload)


def test_spec_search_empty_query(tmp_path: Path) -> None:
    """Scenario 4: a blank query is refused with empty_query."""

    _make_fixture(tmp_path)

    async def scenario() -> dict[str, Any]:
        app = create_app(str(tmp_path))
        client = _client(app)
        async with _app_lifespan(app):
            await client.initialize()
            await client.notify_initialized()
            result = await client.call_tool("spec_search", {"project": "alpha", "query": "  "})
        return _tool_payload(result)

    payload = asyncio.run(scenario())
    assert payload == {"error": "empty_query", "message": "нужна строка поиска"}
    assert "hits" not in payload


def test_spec_search_unknown_kind(tmp_path: Path) -> None:
    """Scenario 5: an unknown kind is refused with unknown_kind."""

    _make_fixture(tmp_path)

    async def scenario() -> dict[str, Any]:
        app = create_app(str(tmp_path))
        client = _client(app)
        async with _app_lifespan(app):
            await client.initialize()
            await client.notify_initialized()
            result = await client.call_tool(
                "spec_search", {"project": "alpha", "kind": "nope", "query": "001"}
            )
        return _tool_payload(result)

    payload = asyncio.run(scenario())
    assert payload["error"] == "unknown_kind"


def test_spec_search_project_refusals(tmp_path: Path) -> None:
    """Scenario 6: ambiguous and outside_root refusals reuse project resolution,
    and neither refusal response leaks any document text."""

    _make_fixture(tmp_path)

    async def scenario() -> tuple[dict[str, Any], dict[str, Any]]:
        app = create_app(str(tmp_path))
        client = _client(app)
        async with _app_lifespan(app):
            await client.initialize()
            await client.notify_initialized()
            ambiguous = await client.call_tool("spec_search", {"query": "001"})
            escape = await client.call_tool("spec_search", {"project": "../escape", "query": "001"})
        return _tool_payload(ambiguous), _tool_payload(escape)

    ambiguous, escape = asyncio.run(scenario())
    assert ambiguous == {"ambiguous": True, "projects": ["alpha", "beta"]}
    assert escape == {"error": "outside_root"}
    assert BETA_WORD not in json.dumps(ambiguous)
    assert PAY_WORD not in json.dumps(escape)


def test_tools_list_has_projects_and_spec_search(tmp_path: Path) -> None:
    """Scenario 7: tools/list still lists `projects` and now also `spec_search`."""

    _make_fixture(tmp_path)

    async def scenario() -> list[str]:
        app = create_app(str(tmp_path))
        client = _client(app)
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
        return [tool["name"] for tool in listing["result"]["tools"]]

    names = asyncio.run(scenario())
    assert "projects" in names
    assert "spec_search" in names
