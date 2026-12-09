"""Unit tests for src/specserver/paths.py resolve_project (spec 001, FR-004/005/006/007/010)."""

from pathlib import Path

from specserver.paths import Outcome, resolve_project


def make_project(base: Path, name: str, marker: str = "specs") -> Path:
    p = base / name
    (p / marker).mkdir(parents=True)
    return p


def tree_snapshot(root: Path) -> set[str]:
    return {str(p.relative_to(root)) for p in root.rglob("*")}


def test_root_is_project_no_name_selects_root(tmp_path: Path) -> None:
    (tmp_path / "specs").mkdir()
    res = resolve_project(None, tmp_path)
    assert res.outcome is Outcome.SELECTED
    assert res.path == tmp_path.resolve()
    assert res.candidates == ()


def test_root_is_project_does_not_list_candidates(tmp_path: Path) -> None:
    make_project(tmp_path, "alpha")
    (tmp_path / "specs").mkdir()
    res = resolve_project(None, tmp_path)
    assert res.outcome is Outcome.SELECTED
    assert res.path == tmp_path.resolve()
    assert res.candidates == ()
    assert "alpha" not in res.candidates


def test_relative_name_with_specs_marker_selected(tmp_path: Path) -> None:
    project = make_project(tmp_path, "alpha")
    res = resolve_project("alpha", tmp_path)
    assert res.outcome is Outcome.SELECTED
    assert res.path == project.resolve()
    assert res.candidates == ()


def test_relative_name_with_specify_marker_selected(tmp_path: Path) -> None:
    project = make_project(tmp_path, "beta", marker=".specify")
    res = resolve_project("beta", tmp_path)
    assert res.outcome is Outcome.SELECTED
    assert res.path == project.resolve()


def test_absolute_name_outside_root(tmp_path: Path) -> None:
    res = resolve_project(str(tmp_path.parent / "elsewhere"), tmp_path)
    assert res.outcome is Outcome.OUTSIDE_ROOT
    assert res.path is None
    assert res.candidates == ()


def test_absolute_name_inside_root_also_outside_root(tmp_path: Path) -> None:
    """GAP-2: even an absolute path pointing inside the root is rejected (FR-004)."""
    make_project(tmp_path, "alpha")
    res = resolve_project(str(tmp_path / "alpha"), tmp_path)
    assert res.outcome is Outcome.OUTSIDE_ROOT
    assert res.path is None
    assert res.candidates == ()


def test_parent_ref_name_outside_root(tmp_path: Path) -> None:
    res = resolve_project("../elsewhere", tmp_path)
    assert res.outcome is Outcome.OUTSIDE_ROOT
    assert res.path is None


def test_symlink_pointing_outside_root_rejected(tmp_path: Path) -> None:
    outside = tmp_path.parent / "outside-project"
    (outside / "specs").mkdir(parents=True)
    (tmp_path / "link").symlink_to(outside)
    res = resolve_project("link", tmp_path)
    assert res.outcome is Outcome.OUTSIDE_ROOT
    assert res.path is None
    assert str(outside) not in str(res.path)


def test_symlink_to_project_inside_root_accepted(tmp_path: Path) -> None:
    target = make_project(tmp_path, "real")
    (tmp_path / "alias").symlink_to(target, target_is_directory=True)
    res = resolve_project("alias", tmp_path)
    assert res.outcome is Outcome.SELECTED
    assert res.path == target.resolve()


def test_child_symlink_escaping_root_not_listed(tmp_path: Path) -> None:
    """GAP-3: a child symlink escaping the root is not a listing candidate."""
    outside = tmp_path.parent / "outside-project-escape"
    (outside / "specs").mkdir(parents=True)
    (tmp_path / "escape").symlink_to(outside, target_is_directory=True)
    res = resolve_project(None, tmp_path)
    assert res.outcome is Outcome.NO_PROJECTS
    assert res.candidates == ()
    assert "escape" not in res.candidates


def test_marker_dir_symlink_escaping_root_not_a_project(tmp_path: Path) -> None:
    """GAP-3: a symlinked marker dir (specs/) escaping the root is not a project marker."""
    outside = tmp_path.parent / "outside-specs"
    outside.mkdir()
    project = tmp_path / "tricky"
    project.mkdir()
    (project / "specs").symlink_to(outside, target_is_directory=True)
    res = resolve_project("tricky", tmp_path)
    assert res.outcome is Outcome.NOT_A_PROJECT
    assert res.path is None
    # ...and it is not listed as a candidate either.
    listing = resolve_project(None, tmp_path)
    assert listing.outcome is Outcome.NO_PROJECTS
    assert "tricky" not in listing.candidates


def test_symlink_to_project_inside_root_listed_as_candidate(tmp_path: Path) -> None:
    """GAP-3: a symlink resolving to a directory inside the root is still listed."""
    target = make_project(tmp_path, "real")
    (tmp_path / "alias").symlink_to(target, target_is_directory=True)
    res = resolve_project(None, tmp_path)
    assert res.outcome is Outcome.AMBIGUOUS
    assert res.candidates == ("alias", "real")


def test_nul_byte_in_name_mapped_to_not_a_project(tmp_path: Path) -> None:
    """GAP-4: a raw OS error (embedded NUL byte) is mapped, never raised."""
    res = resolve_project("bad\0name", tmp_path)
    assert res.outcome is Outcome.NOT_A_PROJECT
    assert res.path is None


def test_missing_root_no_name_no_projects(tmp_path: Path) -> None:
    """GAP-6: a missing WORK_ROOT with no name yields NO_PROJECTS, never raises."""
    missing = tmp_path / "missing-work-root"
    res = resolve_project(None, missing)
    assert res.outcome is Outcome.NO_PROJECTS
    assert res.path is None
    assert res.candidates == ()


def test_existing_dir_without_markers_not_a_project(tmp_path: Path) -> None:
    (tmp_path / "plain").mkdir()
    res = resolve_project("plain", tmp_path)
    assert res.outcome is Outcome.NOT_A_PROJECT
    assert res.path is None


def test_empty_root_no_name_no_projects(tmp_path: Path) -> None:
    res = resolve_project(None, tmp_path)
    assert res.outcome is Outcome.NO_PROJECTS
    assert res.path is None
    assert res.candidates == ()


def test_single_project_subdir_no_name_ambiguous_with_candidate(tmp_path: Path) -> None:
    make_project(tmp_path, "only")
    res = resolve_project(None, tmp_path)
    assert res.outcome is Outcome.AMBIGUOUS
    assert res.candidates == ("only",)
    assert res.path is None


def test_multiple_projects_no_name_ambiguous_lists_all(tmp_path: Path) -> None:
    make_project(tmp_path, "alpha")
    make_project(tmp_path, "beta")
    res = resolve_project(None, tmp_path)
    assert res.outcome is Outcome.AMBIGUOUS
    assert res.candidates == ("alpha", "beta")
    assert res.path is None


def test_resolve_does_not_modify_tree(tmp_path: Path) -> None:
    make_project(tmp_path, "alpha")
    make_project(tmp_path, "beta")
    (tmp_path / "plain").mkdir()
    before = tree_snapshot(tmp_path)
    resolve_project(None, tmp_path)
    resolve_project("alpha", tmp_path)
    resolve_project("../escape", tmp_path)
    resolve_project("plain", tmp_path)
    assert tree_snapshot(tmp_path) == before
