"""SpecServer MCP server: streamable-HTTP app with /mcp and /health.

MCP endpoint: POST /mcp (streamable HTTP, sessions via Mcp-Session-Id;
clients must send a Host header with a port). The FastMCP session
manager runs in the outer Starlette lifespan — Starlette Mount does not
propagate nested lifespans. Liveness is GET /health only.
"""

from __future__ import annotations

import asyncio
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

from specserver.calllog import logged_call_tool, logged_tool
from specserver.health import health_payload
from specserver.pack import pack_payload
from specserver.paths import Outcome, resolve_project
from specserver.queue import queue_payload
from specserver.run import run_payload
from specserver.search import search_payload
from specserver.store import (
    InvalidSlotError,
    StoreOutcome,
    import_files,
    init_slot,
    validate_name,
)

SESSION_HEADER = "mcp-session-id"

_INVALID_SLOT_MESSAGE = "имя слота: один сегмент без / и .."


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


def _slot_error(result: Any, slot_name: str) -> dict[str, Any] | None:
    """Map a StoreResult outcome to a contract error payload, or None on success."""
    outcome = result.outcome
    if outcome in (StoreOutcome.CREATED, StoreOutcome.IMPORTED):
        return None
    if outcome is StoreOutcome.ALREADY_INITIALIZED:
        return {"error": "already_initialized", "slot": slot_name}
    if outcome is StoreOutcome.INVALID_SLOT:
        return {"error": "invalid_slot", "message": _INVALID_SLOT_MESSAGE}
    if outcome is StoreOutcome.OUTSIDE_ROOT:
        return {"error": "outside_root"}
    if outcome in (
        StoreOutcome.INVALID_PATH,
        StoreOutcome.EMPTY_FILES,
        StoreOutcome.DUPLICATE_PATH,
        StoreOutcome.TOO_LARGE,
    ):
        payload: dict[str, Any] = {"error": outcome.value}
        if outcome is not StoreOutcome.EMPTY_FILES and result.path is not None:
            payload["path"] = result.path
        return payload
    return {"error": "write_failed", "message": "slot write failed"}


def create_app(work_root: str | None = None) -> Starlette:
    mcp = FastMCP("specserver")
    root = work_root or os.environ.get("WORK_ROOT", "/work")
    skeleton = Path(os.environ.get("SPECKIT_SKELETON", "/opt/speckit-skeleton"))
    slot_locks: dict[str, asyncio.Lock] = {}

    def _check_slot(slot: str) -> tuple[dict[str, Any] | None, Path | None]:
        """Contract refusal payload and canonical path for a slot name."""
        try:
            resolved = validate_name(Path(root), slot)
        except InvalidSlotError as exc:
            if exc.outcome is StoreOutcome.OUTSIDE_ROOT:
                return {"error": "outside_root"}, None
            return {"error": "invalid_slot", "message": _INVALID_SLOT_MESSAGE}, None
        return None, resolved

    @mcp.tool()
    @logged_tool
    async def projects(
        project: str | None = None,
    ) -> dict[str, Any]:
        """Resolve the project root or pick a project by relative name."""
        return _resolve_payload(project, root)

    @mcp.tool()
    @logged_tool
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
    @logged_tool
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
    @logged_tool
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

    @mcp.tool()
    @logged_tool
    async def run_allowed(
        check: Annotated[
            str,
            Field(
                description=(
                    "Check name from the delivery catalog verbatim: 'pytest' or 'ruff check'. "
                    "Required."
                )
            ),
        ],
        project: Annotated[
            str | None,
            Field(
                description=(
                    "Relative project path inside the work root, resolved like the `projects` tool."
                )
            ),
        ] = None,
    ) -> dict[str, Any]:
        """Run a whitelisted check (pytest, ruff check) in the resolved project."""
        resolved = _resolve_selection(project, root)
        if isinstance(resolved, dict):
            return resolved
        _name, path = resolved
        return await run_payload(check, path)

    @mcp.tool()
    @logged_tool
    async def project_init(
        slot: Annotated[
            str,
            Field(
                description=(
                    "Single-segment slot name; creates <slot>/ with the Spec Kit skeleton."
                )
            ),
        ],
    ) -> dict[str, Any]:
        """Initialize a slot with the Spec Kit skeleton (.specify/ and specs/)."""
        refusal, resolved = _check_slot(slot)
        if refusal is not None or resolved is None:
            return refusal or {}
        lock = slot_locks.setdefault(str(resolved), asyncio.Lock())
        if lock.locked():
            return {"error": "busy"}
        async with lock:
            result = await anyio.to_thread.run_sync(init_slot, Path(root), slot, skeleton)
        error = _slot_error(result, slot)
        if error is not None:
            return error
        return {"selected": slot, "initialized": True, "written": list(result.written)}

    @mcp.tool()
    @logged_tool
    async def spec_import(
        slot: Annotated[
            str,
            Field(description="Single-segment slot name; the skeleton is created if missing."),
        ],
        files: Annotated[
            list[dict[str, str]],
            Field(
                description=(
                    "Files to write, each {path, content}; paths under specs/ or .specify/."
                )
            ),
        ],
    ) -> dict[str, Any]:
        """Import a file set into the slot; existing files not in the set are kept."""
        refusal, resolved = _check_slot(slot)
        if refusal is not None or resolved is None:
            return refusal or {}
        lock = slot_locks.setdefault(str(resolved), asyncio.Lock())
        if lock.locked():
            return {"error": "busy"}
        async with lock:
            result = await anyio.to_thread.run_sync(import_files, Path(root), slot, files, skeleton)
        error = _slot_error(result, slot)
        if error is not None:
            return error
        return {
            "selected": slot,
            "initialized": result.initialized,
            "written": list(result.written),
        }

    # FastMCP.__init__ registered its lowlevel `tools/call` handler bound to
    # mcp.call_tool, and the lowlevel server keeps that captured bound method —
    # so later attribute changes cannot intercept. Re-running the lowlevel
    # call_tool decorator reassigns request_handlers[CallToolRequest] around a
    # wrapper of mcp.call_tool, catching calls that never reach @logged_tool:
    # pydantic argument-validation rejections and unknown tool names.
    mcp._mcp_server.call_tool(validate_input=False)(logged_call_tool(mcp.call_tool))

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
