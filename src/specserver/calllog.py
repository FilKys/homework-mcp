"""Call log (007-call-log-config): one stdout line per tool call.

The record never enters the MCP response; masking is defined by
specs/007-call-log-config/data-model.md, the line shape by
contracts/call-log.md.
"""

from __future__ import annotations

import contextvars
import functools
import json
from collections.abc import Awaitable, Callable
from typing import Any

_SECRET_FRAGMENTS = (
    "password",
    "secret",
    "token",
    "authorization",
    "api_key",
    "apikey",
    "credential",
    "private_key",
)


def redact(value: Any) -> Any:
    """Mask nested args: `content` is omitted, secret-keyed values become '***'."""
    if isinstance(value, dict):
        masked: dict[str, Any] = {}
        for key, item in value.items():
            if key == "content":
                masked[key] = {"omitted": len(item) if isinstance(item, str) else len(str(item))}
            elif any(fragment in key.lower() for fragment in _SECRET_FRAGMENTS):
                masked[key] = "***"
            else:
                masked[key] = redact(item)
        return masked
    if isinstance(value, list):
        return [redact(item) for item in value]
    return value


def format_call(tool: str, args: dict[str, Any], status: str) -> str:
    """One line: `specserver tool=<имя> status=<success|error> args=<json>`."""
    masked = json.dumps(redact(args), ensure_ascii=False, separators=(",", ":"))
    return f"specserver tool={tool} status={status} args={masked}"


# True once a @logged_tool wrapper has produced (or is guaranteed to produce)
# the record for the current tool call, so the FastMCP.call_tool wrapper below
# does not log the same call twice.
_recorded: contextvars.ContextVar[bool] = contextvars.ContextVar(
    "specserver_recorded", default=False
)


def logged_tool(fn: Callable[..., Any]) -> Callable[..., Any]:
    """Print one call-record line after the tool returns or raises, then propagate."""

    @functools.wraps(fn)
    async def wrapper(*args: Any, **kwargs: Any) -> Any:
        _recorded.set(True)
        try:
            result = await fn(*args, **kwargs)
        except Exception:
            print(format_call(fn.__name__, kwargs, "error"), flush=True)
            raise
        status = "error" if isinstance(result, dict) and "error" in result else "success"
        print(format_call(fn.__name__, kwargs, status), flush=True)
        return result

    return wrapper


def logged_call_tool(
    call_tool: Callable[[str, dict[str, Any]], Awaitable[Any]],
) -> Callable[[str, dict[str, Any]], Awaitable[Any]]:
    """Wrap FastMCP.call_tool so calls that never reach a tool still log.

    Argument-validation rejections (pydantic, before the tool function runs)
    and unknown tool names fail inside FastMCP.call_tool and surface here as
    exceptions; @logged_tool has not seen them. When no tool wrapper recorded
    the call, print the error record with the requested name.
    """

    async def wrapper(name: str, arguments: dict[str, Any]) -> Any:
        token = _recorded.set(False)
        try:
            return await call_tool(name, arguments or {})
        except Exception:
            if not _recorded.get():
                print(format_call(name, arguments or {}, "error"), flush=True)
            raise
        finally:
            _recorded.reset(token)

    return wrapper
