"""Unit tests for src/specserver/store.py init/import (spec 006, US1/US2)."""

import os
from pathlib import Path

import pytest

import specserver.store as store_module
from specserver.store import StoreOutcome, import_files, init_slot

SKELETON = Path(__file__).resolve().parents[2] / "skeleton"


def tree_snapshot(root: Path) -> dict[str, str]:
    """Relative path -> content map of every file under root (like integration _snapshot)."""
    return {
        str(p.relative_to(root)): p.read_text(encoding="utf-8")
        for p in sorted(root.rglob("*"))
        if p.is_file()
    }


def test_init_creates_skeleton_only(tmp_path: Path) -> None:
    result = init_slot(tmp_path, "my-app", SKELETON)
    assert result.outcome is StoreOutcome.CREATED
    slot = tmp_path / "my-app"
    assert (slot / ".specify").is_dir()
    assert (slot / "specs").is_dir()
    assert list((slot / "specs").iterdir()) == []
    # G1: the skeleton's specs/.gitkeep marker does not survive init.
    assert not (slot / "specs" / ".gitkeep").exists()


def test_init_twice_rejected_and_unchanged(tmp_path: Path) -> None:
    assert init_slot(tmp_path, "my-app", SKELETON).outcome is StoreOutcome.CREATED
    before = tree_snapshot(tmp_path)
    result = init_slot(tmp_path, "my-app", SKELETON)
    assert result.outcome is StoreOutcome.ALREADY_INITIALIZED
    assert tree_snapshot(tmp_path) == before


@pytest.mark.parametrize("name", ["/abs", "a/b", "..", ""])
def test_init_invalid_slot(tmp_path: Path, name: str) -> None:
    result = init_slot(tmp_path, name, SKELETON)
    assert result.outcome is StoreOutcome.INVALID_SLOT
    if name not in ("..", ""):
        assert not (tmp_path / name).exists()


def test_import_writes_files(tmp_path: Path) -> None:
    files = [
        {"path": "specs/001-demo/spec.md", "content": "# Demo"},
        {"path": ".specify/memory/constitution.md", "content": "# Rules"},
    ]
    result = import_files(tmp_path, "my-app", files, SKELETON)
    assert result.outcome is StoreOutcome.IMPORTED
    assert result.initialized is True
    slot = tmp_path / "my-app"
    assert (slot / "specs/001-demo/spec.md").read_text(encoding="utf-8") == "# Demo"
    assert (slot / ".specify/memory/constitution.md").read_text(encoding="utf-8") == "# Rules"


def test_import_keeps_existing_files(tmp_path: Path) -> None:
    first = [{"path": "specs/001-demo/spec.md", "content": "# Demo"}]
    assert import_files(tmp_path, "my-app", first, SKELETON).outcome is StoreOutcome.IMPORTED
    second = [{"path": "specs/002-more/plan.md", "content": "# More"}]
    result = import_files(tmp_path, "my-app", second, SKELETON)
    assert result.outcome is StoreOutcome.IMPORTED
    slot = tmp_path / "my-app"
    assert (slot / "specs/001-demo/spec.md").read_text(encoding="utf-8") == "# Demo"
    assert (slot / "specs/002-more/plan.md").read_text(encoding="utf-8") == "# More"


BAD_SETS: list[tuple[str, list[dict[str, str]], StoreOutcome]] = [
    ("parent_escape", [{"path": "../x", "content": "x"}], StoreOutcome.OUTSIDE_ROOT),
    ("app_path", [{"path": "src/a.py", "content": "x"}], StoreOutcome.INVALID_PATH),
    ("absolute", [{"path": "/etc/passwd", "content": "x"}], StoreOutcome.OUTSIDE_ROOT),
    (
        "duplicate",
        [
            {"path": "specs/a.md", "content": "x"},
            {"path": "specs/a.md", "content": "y"},
        ],
        StoreOutcome.DUPLICATE_PATH,
    ),
    ("empty", [], StoreOutcome.EMPTY_FILES),
    ("too_large", [{"path": "specs/big.md", "content": "x" * (2_097_153)}], StoreOutcome.TOO_LARGE),
]


@pytest.mark.parametrize(("label", "files", "expected"), BAD_SETS, ids=[b[0] for b in BAD_SETS])
def test_import_rejections_leave_tree_unchanged(
    tmp_path: Path,
    label: str,
    files: list[dict[str, str]],
    expected: StoreOutcome,
) -> None:
    assert init_slot(tmp_path, "my-app", SKELETON).outcome is StoreOutcome.CREATED
    (tmp_path / "my-app" / "specs/001-demo/spec.md").parent.mkdir(parents=True, exist_ok=True)
    (tmp_path / "my-app" / "specs/001-demo/spec.md").write_text("# Demo", encoding="utf-8")
    before = tree_snapshot(tmp_path)
    result = import_files(tmp_path, "my-app", files, SKELETON)
    assert result.outcome is expected
    assert tree_snapshot(tmp_path) == before


def test_skeleton_fixture_exists() -> None:
    assert (SKELETON / ".specify").is_dir()
    assert (SKELETON / "specs").is_dir()


# ---------------------------------------------------------------------------
# G6: slot names with a trailing newline are invalid_slot
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("name", ["my-app\n", "..\n"])
def test_init_invalid_slot_trailing_newline(tmp_path: Path, name: str) -> None:
    result = init_slot(tmp_path, name, SKELETON)
    assert result.outcome is StoreOutcome.INVALID_SLOT


@pytest.mark.parametrize("name", ["my-app\n", "..\n"])
def test_import_invalid_slot_trailing_newline(tmp_path: Path, name: str) -> None:
    files = [{"path": "specs/001-demo/spec.md", "content": "# Demo"}]
    result = import_files(tmp_path, name, files, SKELETON)
    assert result.outcome is StoreOutcome.INVALID_SLOT


# ---------------------------------------------------------------------------
# G4: invalid_path / duplicate_path / too_large refusals carry the offending path
# ---------------------------------------------------------------------------


PATH_CASES: list[tuple[str, list[dict[str, str]], StoreOutcome, str]] = [
    ("invalid_path", [{"path": "src/a.py", "content": "x"}], StoreOutcome.INVALID_PATH, "src/a.py"),
    (
        "duplicate",
        [
            {"path": "specs/a.md", "content": "x"},
            {"path": "specs/a.md", "content": "y"},
        ],
        StoreOutcome.DUPLICATE_PATH,
        "specs/a.md",
    ),
    (
        "too_large",
        [{"path": "specs/big.md", "content": "x" * (2_097_153)}],
        StoreOutcome.TOO_LARGE,
        "specs/big.md",
    ),
]


@pytest.mark.parametrize(
    ("label", "files", "expected", "expected_path"),
    PATH_CASES,
    ids=[case[0] for case in PATH_CASES],
)
def test_import_rejections_carry_path(
    tmp_path: Path,
    label: str,
    files: list[dict[str, str]],
    expected: StoreOutcome,
    expected_path: str,
) -> None:
    result = import_files(tmp_path, "my-app", files, SKELETON)
    assert result.outcome is expected
    assert result.path == expected_path


# ---------------------------------------------------------------------------
# G3: a failure mid-swap rolls the slot back to the pre-request state
# ---------------------------------------------------------------------------


def test_import_swap_failure_rolls_back(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """If os.replace fails while swapping the staged tree in, the slot is untouched."""
    assert init_slot(tmp_path, "my-app", SKELETON).outcome is StoreOutcome.CREATED
    slot = tmp_path / "my-app"
    (slot / "specs/001-demo").mkdir(parents=True)
    (slot / "specs/001-demo/spec.md").write_text("# Demo", encoding="utf-8")
    (slot / ".specify/memory/constitution.md").write_text("# Rules", encoding="utf-8")
    before = tree_snapshot(tmp_path)

    real_replace = os.replace

    def failing_replace(src: object, dst: object) -> None:
        # Fail exactly when the staged specs tree is swapped into the slot,
        # i.e. after the originals were moved to .backup.*.
        if ".staging." in str(src) and str(src).endswith("specs"):
            raise OSError("simulated mid-swap failure")
        real_replace(src, dst)  # type: ignore[arg-type]

    monkeypatch.setattr(store_module.os, "replace", failing_replace)

    files = [{"path": "specs/002-new/spec.md", "content": "# New"}]
    result = import_files(tmp_path, "my-app", files, SKELETON)
    assert result.outcome is StoreOutcome.WRITE_FAILED
    assert tree_snapshot(tmp_path) == before
    assert (slot / "specs/001-demo/spec.md").read_text(encoding="utf-8") == "# Demo"
    # No staging or backup leftovers in the slot.
    assert sorted(p.name for p in slot.iterdir()) == [".specify", "specs"]


# ---------------------------------------------------------------------------
# G5: import into an existing directory without markers lays the skeleton
# ---------------------------------------------------------------------------


def test_import_into_unmarked_dir_lays_skeleton(tmp_path: Path) -> None:
    slot = tmp_path / "my-app"
    slot.mkdir()
    (slot / "README.md").write_text("stray file", encoding="utf-8")
    files = [{"path": "specs/001-demo/spec.md", "content": "# Demo"}]
    result = import_files(tmp_path, "my-app", files, SKELETON)
    assert result.outcome is StoreOutcome.IMPORTED
    assert result.initialized is True
    assert (slot / ".specify" / "memory" / "constitution.md").is_file()
    assert (slot / "specs" / "001-demo" / "spec.md").read_text(encoding="utf-8") == "# Demo"
    assert (slot / "README.md").read_text(encoding="utf-8") == "stray file"
