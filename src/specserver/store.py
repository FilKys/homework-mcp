from __future__ import annotations

import os
import posixpath
import re
import shutil
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import Any
from uuid import uuid4

_FS_ERRORS = (ValueError, OSError)

_SLOT_NAME_RE = re.compile(r"^[A-Za-z0-9._][A-Za-z0-9._-]*$")
_MAX_FILE_BYTES = 2_097_152
_ALLOWED_PREFIXES: tuple[str, ...] = ("specs/", ".specify/")
_SLOT_MARKERS: tuple[str, ...] = ("specs", ".specify")


class StoreOutcome(Enum):
    CREATED = "created"
    IMPORTED = "imported"
    ALREADY_INITIALIZED = "already_initialized"
    INVALID_SLOT = "invalid_slot"
    OUTSIDE_ROOT = "outside_root"
    INVALID_PATH = "invalid_path"
    EMPTY_FILES = "empty_files"
    DUPLICATE_PATH = "duplicate_path"
    TOO_LARGE = "too_large"
    WRITE_FAILED = "write_failed"


@dataclass(frozen=True)
class StoreResult:
    outcome: StoreOutcome
    slot: Path | None = None
    written: tuple[str, ...] = ()
    initialized: bool = False
    path: str | None = None


def _inside_root(resolved: Path, resolved_root: Path) -> bool:
    try:
        resolved.relative_to(resolved_root)
    except ValueError:
        return False
    return True


def validate_name(root: Path, name: str) -> Path:
    if not isinstance(name, str) or not _SLOT_NAME_RE.fullmatch(name) or name in (".", ".."):
        raise InvalidSlotError(StoreOutcome.INVALID_SLOT)
    resolved_root = root.resolve()
    slot = resolved_root / name
    resolved_slot = slot.resolve()
    if not _inside_root(resolved_slot, resolved_root) or resolved_slot == resolved_root:
        raise InvalidSlotError(StoreOutcome.OUTSIDE_ROOT)
    return resolved_slot


class InvalidSlotError(Exception):
    def __init__(self, outcome: StoreOutcome, path: str | None = None) -> None:
        super().__init__(outcome.value)
        self.outcome = outcome
        self.path = path


def _is_initialized(slot: Path) -> bool:
    return any((slot / marker).is_dir() for marker in _SLOT_MARKERS)


def _apply_skeleton(slot: Path, skeleton: Path) -> None:
    """Copy the skeleton into the slot without clobbering existing files."""
    shutil.copytree(skeleton, slot, dirs_exist_ok=True)
    gitkeep = slot / "specs" / ".gitkeep"
    if gitkeep.is_file():
        gitkeep.unlink()


def init_slot(root: Path, name: str, skeleton: Path) -> StoreResult:
    """Initialize an empty slot with the Spec Kit skeleton."""
    try:
        slot = validate_name(root, name)
    except InvalidSlotError as exc:
        return StoreResult(outcome=exc.outcome)
    if _is_initialized(slot):
        return StoreResult(outcome=StoreOutcome.ALREADY_INITIALIZED, slot=slot)
    try:
        _apply_skeleton(slot, skeleton)
    except _FS_ERRORS:
        return StoreResult(outcome=StoreOutcome.WRITE_FAILED, slot=slot)
    return StoreResult(
        outcome=StoreOutcome.CREATED,
        slot=slot,
        written=(".specify/", "specs/"),
        initialized=True,
    )


def _validate_file_set(files: list[dict[str, Any]]) -> dict[str, str]:
    """Validate the file set; return mapping path -> content or raise on the outcome."""
    if not files:
        raise InvalidSlotError(StoreOutcome.EMPTY_FILES)
    seen: set[str] = set()
    mapping: dict[str, str] = {}
    for item in files:
        raw_path = item.get("path")
        content = item.get("content")
        if not isinstance(raw_path, str) or not isinstance(content, str):
            raise InvalidSlotError(StoreOutcome.INVALID_PATH)
        path = posixpath.normpath(raw_path)
        if "\x00" in path or posixpath.isabs(path) or ".." in path.split("/"):
            raise InvalidSlotError(StoreOutcome.OUTSIDE_ROOT)
        if not any(path.startswith(prefix) for prefix in _ALLOWED_PREFIXES):
            raise InvalidSlotError(StoreOutcome.INVALID_PATH, path)
        try:
            encoded = content.encode("utf-8")
        except UnicodeEncodeError:
            raise InvalidSlotError(StoreOutcome.INVALID_PATH, path) from None
        if len(encoded) > _MAX_FILE_BYTES:
            raise InvalidSlotError(StoreOutcome.TOO_LARGE, path)
        if path in seen:
            raise InvalidSlotError(StoreOutcome.DUPLICATE_PATH, path)
        seen.add(path)
        mapping[path] = content
    return mapping


def _copy_tree(source: Path, destination: Path) -> None:
    if source.is_dir():
        shutil.copytree(source, destination)
    else:
        destination.mkdir(parents=True, exist_ok=True)


def import_files(root: Path, name: str, files: list[dict[str, Any]], skeleton: Path) -> StoreResult:
    """Import a validated file set into the slot, atomically replacing specs/ and .specify/."""
    try:
        slot = validate_name(root, name)
    except InvalidSlotError as exc:
        return StoreResult(outcome=exc.outcome)
    if not files:
        return StoreResult(outcome=StoreOutcome.EMPTY_FILES, slot=slot)
    try:
        mapping = _validate_file_set(files)
    except InvalidSlotError as exc:
        return StoreResult(outcome=exc.outcome, slot=slot, path=exc.path)

    existed = _is_initialized(slot)
    slot_existed = slot.exists()
    if not existed:
        try:
            _apply_skeleton(slot, skeleton)
        except _FS_ERRORS:
            if not slot_existed:
                shutil.rmtree(slot, ignore_errors=True)
            return StoreResult(outcome=StoreOutcome.WRITE_FAILED, slot=slot)

    # Staging and backups live inside the slot: all writes stay under slot/.
    token = uuid4().hex
    staging = slot / f".staging.{token}"
    specs_stage = staging / "specs"
    specify_stage = staging / ".specify"
    backups: list[tuple[Path, Path]] = []  # (backup path, original path)
    swapped = False

    def _restore_backups() -> None:
        for backup, original in reversed(backups):
            shutil.rmtree(original, ignore_errors=True)
            try:
                os.replace(backup, original)
            except OSError:
                pass

    try:
        staging.mkdir(parents=True)
        _copy_tree(slot / "specs", specs_stage)
        _copy_tree(slot / ".specify", specify_stage)
        for rel_path, content in mapping.items():
            target = staging / rel_path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content, encoding="utf-8")
        # Move the old trees aside before replacing, so a failed swap can be
        # rolled back to the pre-request state instead of losing content.
        for marker in _SLOT_MARKERS:
            original = slot / marker
            if original.exists():
                backup = slot / f".backup.{token}.{marker}"
                os.replace(original, backup)
                backups.append((backup, original))
        swapped = True
        os.replace(specs_stage, slot / "specs")
        os.replace(specify_stage, slot / ".specify")
    except _FS_ERRORS:
        if swapped:
            # After the swap started, slot/<marker> holds new content; remove
            # it so the rollback can restore the originals underneath.
            for marker in _SLOT_MARKERS:
                replaced = slot / marker
                if replaced.exists() and not any(
                    original == replaced for _backup, original in backups
                ):
                    shutil.rmtree(replaced, ignore_errors=True)
        _restore_backups()
        shutil.rmtree(staging, ignore_errors=True)
        return StoreResult(outcome=StoreOutcome.WRITE_FAILED, slot=slot)

    shutil.rmtree(staging, ignore_errors=True)
    for backup, _original in backups:
        shutil.rmtree(backup, ignore_errors=True)
    return StoreResult(
        outcome=StoreOutcome.IMPORTED,
        slot=slot,
        written=tuple(sorted(mapping)),
        initialized=not existed,
    )
