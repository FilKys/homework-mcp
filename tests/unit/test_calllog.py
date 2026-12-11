"""Unit tests (007-call-log-config): redact, format_call and logged_tool."""

from __future__ import annotations

import asyncio

import pytest

from specserver.calllog import format_call, logged_tool, redact


def test_redact_content_omitted() -> None:
    """SC-003: content of any type becomes {"omitted": N} and the text is gone."""
    assert redact({"content": "x" * 24}) == {"content": {"omitted": 24}}
    assert redact({"files": [{"path": "a.md", "content": "body"}]}) == {
        "files": [{"path": "a.md", "content": {"omitted": 4}}]
    }
    assert redact({"content": 12345}) == {"content": {"omitted": 5}}


def test_redact_secret_keys() -> None:
    assert redact({"token": "abc"}) == {"token": "***"}
    assert redact({"API_KEY": "k", "nested": {"private_key": "p"}}) == {
        "API_KEY": "***",
        "nested": {"private_key": "***"},
    }


def test_redact_plain_values_untouched() -> None:
    args = {"query": "001", "kind": None, "project": "short-form", "limit": 5, "flag": True}
    assert redact(args) == args
    assert redact({"path": "specs/001/spec.md", "files": []}) == {
        "path": "specs/001/spec.md",
        "files": [],
    }


def test_format_call_spec_search_example() -> None:
    args = {"query": "001", "kind": None, "project": "short-form"}
    line = format_call("spec_search", args, "success")
    expected = (
        'specserver tool=spec_search status=success '
        'args={"query":"001","kind":null,"project":"short-form"}'
    )
    assert line == expected


def test_format_call_error_status() -> None:
    assert (
        format_call("project_init", {"slot": "../escape"}, "error")
        == 'specserver tool=project_init status=error args={"slot":"../escape"}'
    )


def test_logged_tool_error_dict(capsys: pytest.CaptureFixture[str]) -> None:
    """FR-006: a dict with a top-level `error` key is logged as status=error."""

    @logged_tool
    async def tool() -> dict[str, str]:
        return {"error": "not_found"}

    assert asyncio.run(tool()) == {"error": "not_found"}
    out = capsys.readouterr().out
    assert out == 'specserver tool=tool status=error args={}\n'


def test_logged_tool_success_statuses(capsys: pytest.CaptureFixture[str]) -> None:
    """FR-007: failed/ambiguous results still count as success."""

    @logged_tool
    async def failed() -> dict[str, str]:
        return {"status": "failed"}

    @logged_tool
    async def ambiguous() -> dict[str, bool]:
        return {"ambiguous": True}

    assert asyncio.run(failed()) == {"status": "failed"}
    assert asyncio.run(ambiguous()) == {"ambiguous": True}
    out = capsys.readouterr().out
    assert out.count("status=success") == 2
    assert "status=error" not in out


def test_logged_tool_exception_error_and_propagates(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """FR-005/FR-009: an exception is logged as error and re-raised."""

    @logged_tool
    async def boom() -> dict[str, str]:
        raise RuntimeError("boom")

    with pytest.raises(RuntimeError):
        asyncio.run(boom())
    out = capsys.readouterr().out
    assert out == "specserver tool=boom status=error args={}\n"
