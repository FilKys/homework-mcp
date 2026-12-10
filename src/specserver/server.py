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
from typing import Annotated, Any

import anyio
from mcp.server.fastmcp import FastMCP
from pydantic import Field
from starlette.applications import Starlette
from starlette.responses import JSONResponse
from starlette.routing import Route

from specserver.health import health_payload
from specserver.pack import pack_payload
from specserver.paths import Outcome, resolve_project
from specserver.queue import queue_payload
from specserver.search import search_payload

SESSION_HEADER = "mcp-session-id"


def _selected_name(path: Path | None, resolved_root: Path) -> str:
    if path is None:
        return ""
    if path == resolved_root:
        return resolved_root.name
    return str(path.relative_to(resolved_root))


def _resolve_selection(project: str | None, root: str) -> dict[str, Any] | tuple[str, Path]:
    """Contract refusal payload, or (display name, project path) when SELECTED."""
    resolution = resolve_project(project, Path(root))
    match resolution.outcome:
        case Outcome.SELECTED:
            return _selected_name(resolution.path, Path(root).resolve()), resolution.path
        case Outcome.AMBIGUOUS:
            return {"ambiguous": True, "projects": sorted(resolution.candidates)}
        case Outcome.NO_PROJECTS:
            return {"ambiguous": True, "projects": []}
        case Outcome.NOT_A_PROJECT:
            return {"error": "not_a_project"}
        case Outcome.OUTSIDE_ROOT:
            return {"error": "outside_root"}


def _resolve_payload(project: str | None, root: str) -> dict[str, Any]:
    resolved = _resolve_selection(project, root)
    if isinstance(resolved, dict):
        return resolved
    name, _path = resolved
    return {"selected": name, "projects": [name]}


def create_app(work_root: str | None = None) -> Starlette:
    mcp = FastMCP("specserver")
    root = work_root or os.environ.get("WORK_ROOT", "/work")

    @mcp.tool()
    async def projects(
        project: str | None = None,
    ) -> dict[str, Any]:
        """Resolve the project root or pick a project by relative name."""
        return _resolve_payload(project, root)

    @mcp.tool()
    async def spec_search(
        query: Annotated[
            str | None,
            Field(
                description=(
                    "Search terms: a feature number (001), 'number-name' (001-demo), or words. "
                    "All words must appear on one line, case-insensitive. "
                    "May be omitted only with kind=open_questions."
                )
            ),
        ] = None,
        kind: Annotated[
            str | None,
            Field(
                description=(
                    "Optional document kind filter: spec, plan, tasks, contract, "
                    "checklist, constitution, open_questions."
                )
            ),
        ] = None,
        project: Annotated[
            str | None,
            Field(
                description=(
                    "Relative project path inside the work root, resolved like the `projects` tool."
                )
            ),
        ] = None,
    ) -> dict[str, Any]:
        """Search Spec Kit docs of the resolved project; up to 20 hits, `truncated` flags more."""
        resolved = _resolve_selection(project, root)
        if isinstance(resolved, dict):
            return resolved
        name, path = resolved
        return await anyio.to_thread.run_sync(search_payload, query, kind, path, name)

    @mcp.tool()
    async def story_pack(
        feature: Annotated[
            str,
            Field(
                description=(
                    "Feature number (003) or 'number-name' (003-story-pack); "
                    "looked up in specs/ of the resolved project. Required."
                )
            ),
        ],
        story: Annotated[
            str | None,
            Field(
                description=(
                    "Optional story id, e.g. US1; returns the story pack "
                    "with acceptance scenarios and tasks."
                )
            ),
        ] = None,
        requirement: Annotated[
            str | None,
            Field(
                description=(
                    "Optional requirement id, e.g. FR-003; returns the "
                    "requirement pack with related stories."
                )
            ),
        ] = None,
        criterion: Annotated[
            str | None,
            Field(
                description=(
                    "Optional success criterion id, e.g. SC-001; returns "
                    "the criterion pack with related stories."
                )
            ),
        ] = None,
        task: Annotated[
            str | None,
            Field(
                description=(
                    "Optional task id, e.g. T012; returns the task pack; selected over story, "
                    "requirement and criterion when several are given."
                )
            ),
        ] = None,
        project: Annotated[
            str | None,
            Field(
                description=(
                    "Relative project path inside the work root, resolved like the `projects` tool."
                )
            ),
        ] = None,
    ) -> dict[str, Any]:
        """Outline of a feature or one story/requirement/criterion/task pack in one call."""
        resolved = _resolve_selection(project, root)
        if isinstance(resolved, dict):
            return resolved
        name, path = resolved
        return await anyio.to_thread.run_sync(
            pack_payload, feature, story, requirement, criterion, task, path, name
        )

    @mcp.tool()
    async def next_tasks(
        feature: Annotated[
            str | None,
            Field(
                description=(
                    "Feature number (004), 'number-name' (004-next-tasks), or empty/omitted "
                    "to take the current branch of the resolved project. "
                    "The branch must look like 'number-name'."
                )
            ),
        ] = None,
        project: Annotated[
            str | None,
            Field(
                description=(
                    "Relative project path inside the work root, resolved like the `projects` tool."
                )
            ),
        ] = None,
    ) -> dict[str, Any]:
        """Queue of open, unblocked tasks of a feature, in one call."""
        resolved = _resolve_selection(project, root)
        if isinstance(resolved, dict):
            return resolved
        name, path = resolved
        return await anyio.to_thread.run_sync(queue_payload, feature, path, name)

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
