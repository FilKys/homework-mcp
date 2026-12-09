"""SpecServer MCP server: streamable-HTTP app with /mcp and /health.

MCP endpoint: POST /mcp (streamable HTTP, sessions via Mcp-Session-Id;
clients must send a Host header with a port). The FastMCP session
manager runs in the outer Starlette lifespan — Starlette Mount does not
propagate nested lifespans. Liveness is GET /health only.
"""

from __future__ import annotations

import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from mcp.server.fastmcp import FastMCP
from starlette.applications import Starlette
from starlette.responses import JSONResponse
from starlette.routing import Route

from specserver.health import health_payload
from specserver.paths import Outcome, resolve_project

SESSION_HEADER = "mcp-session-id"


def _selected_name(path: Path | None, resolved_root: Path) -> str:
    if path is None:
        return ""
    if path == resolved_root:
        return resolved_root.name
    return str(path.relative_to(resolved_root))


def _resolve_payload(project: str | None, root: str) -> dict[str, Any]:
    resolved_root = Path(root).resolve()
    resolution = resolve_project(project, Path(root))
    match resolution.outcome:
        case Outcome.SELECTED:
            name = _selected_name(resolution.path, resolved_root)
            return {"selected": name, "projects": [name]}
        case Outcome.AMBIGUOUS:
            return {"ambiguous": True, "projects": sorted(resolution.candidates)}
        case Outcome.NO_PROJECTS:
            return {"ambiguous": True, "projects": []}
        case Outcome.NOT_A_PROJECT:
            return {"error": "not_a_project"}
        case Outcome.OUTSIDE_ROOT:
            return {"error": "outside_root"}


def create_app(work_root: str | None = None) -> Starlette:
    mcp = FastMCP("specserver")

    @mcp.tool()
    async def projects(
        project: str | None = None,
    ) -> dict[str, Any]:
        """Resolve the project root or pick a project by relative name."""
        return _resolve_payload(project, work_root or os.environ.get("WORK_ROOT", "/work"))

    # Build the FastMCP streamable app once (creates the session manager),
    # then serve its raw ASGI handler at exactly /mcp so the path is not
    # doubled (/mcp/mcp) and no nested lifespan is needed.
    mcp_app = mcp.streamable_http_app()
    session_manager = mcp.session_manager
    handler = next(
        route.app
        for route in mcp_app.routes
        if getattr(route, "path", None) == mcp.settings.streamable_http_path
    )

    @asynccontextmanager
    async def lifespan(app: Starlette) -> AsyncIterator[None]:
        async with session_manager.run():
            yield

    async def health(request: object) -> JSONResponse:
        return JSONResponse(health_payload())

    return Starlette(
        routes=[
            Route("/health", health, methods=["GET"]),
            Route("/mcp", endpoint=handler, methods=["GET", "POST", "DELETE"]),
        ],
        lifespan=lifespan,
    )
