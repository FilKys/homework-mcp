"""Unit tests for src/specserver/search.py search_payload (spec 002, T006-T009)."""

import shutil
from pathlib import Path

import pytest

from specserver.search import DOC_KINDS, MAX_FILE_BYTES, SEARCH_LIMIT, search_payload


def build_project(root: Path) -> Path:
    """Two features with all five supported documents plus a constitution."""
    for feature in ("001-login", "002-pay"):
        base = root / "specs" / feature
        (base / "contracts").mkdir(parents=True)
        (base / "checklists").mkdir()
        for name in ("spec.md", "plan.md", "tasks.md"):
            (base / name).write_text(f"# {feature} {name}\n", encoding="utf-8")
        (base / "contracts" / "api.md").write_text(
            f"# api {feature}\n", encoding="utf-8"
        )
        (base / "checklists" / "requirements.md").write_text(
            f"# requirements {feature}\n", encoding="utf-8"
        )
    (root / ".specify" / "memory").mkdir(parents=True)
    (root / ".specify" / "memory" / "constitution.md").write_text(
        "# constitution\n", encoding="utf-8"
    )
    return root.resolve()


def tree_snapshot(root: Path) -> set[str]:
    return {str(p.relative_to(root)) for p in root.rglob("*")}


# T006 [US1] FR-002, FR-008, SC-001 — search by feature number


def test_feature_number_returns_reference_hits_per_document(tmp_path: Path) -> None:
    root = build_project(tmp_path)
    res = search_payload("001", None, root, "root")
    assert res["hits"], "expected hits for feature 001"
    assert all(hit["feature"] == "001-login" for hit in res["hits"])
    assert all(hit["path"].startswith("specs/001-login/") for hit in res["hits"])
    assert all("002-pay" not in hit["path"] for hit in res["hits"])
    assert len(res["hits"]) == 5
    assert all(hit["line"] == 1 for hit in res["hits"])


def test_feature_number_with_name_returns_reference_hits(tmp_path: Path) -> None:
    root = build_project(tmp_path)
    res = search_payload("001-login", None, root, "root")
    assert len(res["hits"]) == 5
    assert all(hit["feature"] == "001-login" for hit in res["hits"])
    assert all(hit["line"] == 1 for hit in res["hits"])


def test_unknown_feature_number_returns_empty_answer(tmp_path: Path) -> None:
    root = build_project(tmp_path)
    res = search_payload("999", None, root, "root")
    assert res["hits"] == []
    assert res["truncated"] is False
    assert "error" not in res


def test_feature_number_with_words_searches_inside_feature_only(
    tmp_path: Path,
) -> None:
    root = build_project(tmp_path)
    (root / "specs" / "001-login" / "spec.md").write_text(
        "# 001-login spec\nauthword flow\n", encoding="utf-8"
    )
    (root / "specs" / "002-pay" / "spec.md").write_text(
        "# 002-pay spec\nauthword payment\n", encoding="utf-8"
    )
    res = search_payload("001 authword", None, root, "root")
    assert len(res["hits"]) == 1
    assert res["hits"][0]["feature"] == "001-login"
    assert res["hits"][0]["path"] == "specs/001-login/spec.md"


def test_feature_number_without_directory_and_words_returns_empty(
    tmp_path: Path,
) -> None:
    root = build_project(tmp_path)
    res = search_payload("999 foo", None, root, "root")
    assert res["hits"] == []


# T007 [US2] FR-003, FR-006, FR-007, SC-002, SC-004 — search by words


def test_word_hit_fields_and_answer_shape(tmp_path: Path) -> None:
    root = build_project(tmp_path)
    lines = [
        "# 002-pay spec",
        "## Requirements",
        "The system supports a refund policy.",
        "## Other",
        "unrelated text",
    ]
    (root / "specs" / "002-pay" / "spec.md").write_text(
        "\n".join(lines) + "\n", encoding="utf-8"
    )
    content = "\n".join(lines) + "\n"
    res = search_payload("refund", None, root, "root")
    assert res["project"] == "root"
    assert res["query"] == "refund"
    assert res["kind"] is None
    assert res["limit"] == SEARCH_LIMIT == 20
    assert res["truncated"] is False
    assert len(res["hits"]) == 1
    hit = res["hits"][0]
    assert hit["feature"] == "002-pay"
    assert hit["path"] == "specs/002-pay/spec.md"
    assert hit["heading"] == "Requirements"
    assert hit["line"] == lines.index("The system supports a refund policy.") + 1
    assert hit["fragment"] == "The system supports a refund policy."
    assert hit["kind"] == "spec"
    assert hit["open_question"] is False
    assert len(hit["fragment"]) < len(content)


def test_absent_word_returns_empty(tmp_path: Path) -> None:
    root = build_project(tmp_path)
    res = search_payload("nosuchword", None, root, "root")
    assert res["hits"] == []
    assert res["truncated"] is False


def test_word_search_is_case_insensitive(tmp_path: Path) -> None:
    root = build_project(tmp_path)
    (root / "specs" / "001-login" / "spec.md").write_text(
        "# 001-login spec\nlogin flow starts here\n", encoding="utf-8"
    )
    res = search_payload("LOGIN", None, root, "root")
    assert res["hits"], "expected a case-insensitive match"
    assert any("login flow starts here" == hit["fragment"] for hit in res["hits"])


def test_multiple_words_are_anded_on_the_same_line(tmp_path: Path) -> None:
    root = build_project(tmp_path)
    (root / "specs" / "001-login" / "spec.md").write_text(
        "# 001-login spec\nalpha beta together\nalpha alone\nbeta elsewhere\n",
        encoding="utf-8",
    )
    both = search_payload("alpha beta", None, root, "root")
    assert len(both["hits"]) == 1
    assert both["hits"][0]["fragment"] == "alpha beta together"
    one = search_payload("alpha", None, root, "root")
    assert len(one["hits"]) == 2


def test_hits_capped_at_limit_and_truncated_true(tmp_path: Path) -> None:
    root = build_project(tmp_path)
    lines = ["# 002-pay tasks"] + [f"loopword step {i}" for i in range(25)]
    (root / "specs" / "002-pay" / "tasks.md").write_text(
        "\n".join(lines) + "\n", encoding="utf-8"
    )
    content = "\n".join(lines) + "\n"
    res = search_payload("loopword", None, root, "root")
    assert len(res["hits"]) == SEARCH_LIMIT == 20
    assert res["truncated"] is True
    assert all(len(hit["fragment"]) < len(content) for hit in res["hits"])
    assert all(hit["path"] == "specs/002-pay/tasks.md" for hit in res["hits"])
    keys = [(hit["kind"], hit["path"], hit["line"]) for hit in res["hits"]]
    assert keys == sorted(keys)


def test_fragment_cut_at_300_characters(tmp_path: Path) -> None:
    root = build_project(tmp_path)
    long_line = "longword " + "x" * 400
    (root / "specs" / "001-login" / "spec.md").write_text(
        f"# 001-login spec\n{long_line}\n", encoding="utf-8"
    )
    res = search_payload("longword", None, root, "root")
    assert len(res["hits"]) == 1
    assert len(res["hits"][0]["fragment"]) == 300


# T008 [US3] FR-004, FR-005, SC-003 — kind filter


def test_open_questions_kind_returns_marker_lines_in_spec_only(
    tmp_path: Path,
) -> None:
    root = build_project(tmp_path)
    (root / "specs" / "001-login" / "spec.md").write_text(
        "# 001-login spec\nplain line [without marker]\nmarked [NEEDS CLARIFICATION] authflow\n",
        encoding="utf-8",
    )
    (root / "specs" / "002-pay" / "spec.md").write_text(
        "# 002-pay spec\nalso [NEEDS CLARIFICATION] here\n", encoding="utf-8"
    )
    (root / "specs" / "001-login" / "plan.md").write_text(
        "# 001-login plan\nplan marker [NEEDS CLARIFICATION] ignored\n",
        encoding="utf-8",
    )
    res = search_payload(None, "open_questions", root, "root")
    assert len(res["hits"]) == 2
    assert all(hit["open_question"] is True for hit in res["hits"])
    assert {hit["path"] for hit in res["hits"]} == {
        "specs/001-login/spec.md",
        "specs/002-pay/spec.md",
    }
    assert all(not hit["path"].endswith("plan.md") for hit in res["hits"])
    assert all("without marker" not in hit["fragment"] for hit in res["hits"])


def test_open_questions_kind_with_word_query(tmp_path: Path) -> None:
    root = build_project(tmp_path)
    (root / "specs" / "001-login" / "spec.md").write_text(
        "# 001-login spec\nmarked [NEEDS CLARIFICATION] authflow\n"
        "other [NEEDS CLARIFICATION] else\n",
        encoding="utf-8",
    )
    (root / "specs" / "002-pay" / "spec.md").write_text(
        "# 002-pay spec\nunrelated [NEEDS CLARIFICATION] note\n", encoding="utf-8"
    )
    res = search_payload("authflow", "open_questions", root, "root")
    assert len(res["hits"]) == 1
    assert res["hits"][0]["path"] == "specs/001-login/spec.md"
    assert res["hits"][0]["open_question"] is True
    assert "authflow" in res["hits"][0]["fragment"]


def test_tasks_kind_returns_only_tasks_documents(tmp_path: Path) -> None:
    root = build_project(tmp_path)
    for name in ("spec.md", "tasks.md"):
        (root / "specs" / "001-login" / name).write_text(
            f"# 001-login {name}\nsharedword lives here\n", encoding="utf-8"
        )
    res = search_payload("sharedword", "tasks", root, "root")
    assert res["hits"], "expected hits from tasks.md"
    assert all(hit["path"].endswith("tasks.md") for hit in res["hits"])
    assert all(hit["kind"] == "tasks" for hit in res["hits"])


def test_no_kind_covers_all_kinds_including_constitution(tmp_path: Path) -> None:
    root = build_project(tmp_path)
    feature_docs = [
        "spec.md",
        "plan.md",
        "tasks.md",
        "contracts/api.md",
        "checklists/requirements.md",
    ]
    for feature in ("001-login", "002-pay"):
        for rel in feature_docs:
            path = root / "specs" / feature / rel
            path.write_text(f"# {rel}\neverykind here\n", encoding="utf-8")
    (root / ".specify" / "memory" / "constitution.md").write_text(
        "# constitution\neverykind here\n", encoding="utf-8"
    )
    res = search_payload("everykind", None, root, "root")
    kinds = {hit["kind"] for hit in res["hits"]}
    assert {"spec", "plan", "tasks", "contract", "checklist", "constitution"} <= kinds
    constitution_hits = [
        hit for hit in res["hits"] if hit["kind"] == "constitution"
    ]
    assert len(constitution_hits) == 1
    assert constitution_hits[0]["feature"] == ""
    assert constitution_hits[0]["path"] == ".specify/memory/constitution.md"


def test_marker_line_matches_ordinary_word_search_once(tmp_path: Path) -> None:
    root = build_project(tmp_path)
    (root / "specs" / "001-login" / "spec.md").write_text(
        "# 001-login spec\nclarityword [NEEDS CLARIFICATION] pending\n",
        encoding="utf-8",
    )
    res = search_payload("clarityword", None, root, "root")
    assert len(res["hits"]) == 1
    assert res["hits"][0]["open_question"] is True
    assert "clarityword [NEEDS CLARIFICATION] pending" == res["hits"][0]["fragment"]


# T009 [US3] edge cases, FR-001, FR-007


@pytest.mark.parametrize("query", ["", "   ", None])
def test_empty_query_returns_error(tmp_path: Path, query: str | None) -> None:
    root = build_project(tmp_path)
    res = search_payload(query, None, root, "root")
    assert res == {"error": "empty_query", "message": "нужна строка поиска"}
    assert "hits" not in res


def test_unknown_kind_returns_error_with_kinds(tmp_path: Path) -> None:
    root = build_project(tmp_path)
    res = search_payload("word", "nope", root, "root")
    assert res["error"] == "unknown_kind"
    assert res["kinds"] == list(DOC_KINDS)


def test_unknown_kind_wins_over_empty_query(tmp_path: Path) -> None:
    root = build_project(tmp_path)
    res = search_payload("", "nope", root, "root")
    assert res["error"] == "unknown_kind"
    assert res["kinds"] == list(DOC_KINDS)


def test_constitution_kind_excluded_from_feature_search(tmp_path: Path) -> None:
    root = build_project(tmp_path)
    (root / ".specify" / "memory" / "constitution.md").write_text(
        "# constitution\n001 appears here\n", encoding="utf-8"
    )
    res = search_payload("001", "constitution", root, "root")
    assert res["hits"] == []


def test_symlink_escaping_project_is_not_read(tmp_path: Path) -> None:
    root = build_project(tmp_path)
    outside = tmp_path.parent / f"outside-search-{tmp_path.name}"
    outside.mkdir(exist_ok=True)
    (outside / "secret.md").write_text(
        "# outside\nleakword only here\n", encoding="utf-8"
    )
    link = root / "specs" / "001-login" / "contracts" / "escape.md"
    try:
        link.symlink_to(outside / "secret.md")
    except OSError:
        pytest.skip("symlinks cannot be created on this filesystem")
    res = search_payload("leakword", None, root, "root")
    assert res["hits"] == []


def test_search_does_not_modify_tree(tmp_path: Path) -> None:
    root = build_project(tmp_path)
    before = tree_snapshot(root)
    search_payload("001", None, root, "root")
    search_payload("constitution", None, root, "root")
    search_payload(None, "open_questions", root, "root")
    search_payload("word", "tasks", root, "root")
    assert tree_snapshot(root) == before


def test_paths_are_relative_with_forward_slashes(tmp_path: Path) -> None:
    root = build_project(tmp_path)
    (root / "specs" / "001-login" / "spec.md").write_text(
        "# 001-login spec\nrelpath word\n", encoding="utf-8"
    )
    res = search_payload("relpath", None, root, "root")
    assert res["hits"]
    for hit in res["hits"]:
        assert "\\" not in hit["path"]
        assert not hit["path"].startswith("/")
        assert str(root) not in hit["path"]


# CR gaps


def test_gap2_bare_and_colon_marker_forms_are_open_questions(tmp_path: Path) -> None:
    root = build_project(tmp_path)
    (root / "specs" / "001-login" / "spec.md").write_text(
        "# 001-login spec\nplain line\n[NEEDS CLARIFICATION]\n"
        "[NEEDS CLARIFICATION: auth method not specified]\n",
        encoding="utf-8",
    )
    res = search_payload(None, "open_questions", root, "root")
    fragments = {hit["fragment"] for hit in res["hits"]}
    assert "[NEEDS CLARIFICATION]" in fragments
    assert "[NEEDS CLARIFICATION: auth method not specified]" in fragments
    assert all(hit["open_question"] is True for hit in res["hits"])


def test_gap2_colon_marker_found_alone_and_flagged_in_word_search(
    tmp_path: Path,
) -> None:
    root = build_project(tmp_path)
    (root / "specs" / "001-login" / "spec.md").write_text(
        "# 001-login spec\n[NEEDS CLARIFICATION: gapmark pending]\n",
        encoding="utf-8",
    )
    by_kind = search_payload(None, "open_questions", root, "root")
    assert len(by_kind["hits"]) == 1
    assert by_kind["hits"][0]["open_question"] is True
    assert "[NEEDS CLARIFICATION: gapmark pending]" == by_kind["hits"][0]["fragment"]
    by_word = search_payload("gapmark", None, root, "root")
    assert len(by_word["hits"]) == 1
    assert by_word["hits"][0]["open_question"] is True


def test_gap3_bare_number_matches_distinct_feature_dirs_without_duplicates(
    tmp_path: Path,
) -> None:
    for feature in ("001", "001-login"):
        base = tmp_path.resolve() / "specs" / feature
        base.mkdir(parents=True)
        (base / "spec.md").write_text(f"# {feature} spec\ndupword here\n", encoding="utf-8")
    res = search_payload("dupword", None, tmp_path.resolve(), "root")
    assert [hit["path"] for hit in res["hits"]] == [
        "specs/001/spec.md",
        "specs/001-login/spec.md",
    ]


def test_gap3_open_questions_no_duplicate_feature_dirs(tmp_path: Path) -> None:
    for feature in ("001", "001-login"):
        base = tmp_path.resolve() / "specs" / feature
        base.mkdir(parents=True)
        (base / "spec.md").write_text(
            f"# {feature} spec\n[NEEDS CLARIFICATION] dupword\n", encoding="utf-8"
        )
    res = search_payload("dupword", "open_questions", tmp_path.resolve(), "root")
    assert [hit["path"] for hit in res["hits"]] == [
        "specs/001/spec.md",
        "specs/001-login/spec.md",
    ]
    assert all(hit["open_question"] is True for hit in res["hits"])


def test_gap4_long_heading_is_truncated_to_300(tmp_path: Path) -> None:
    root = build_project(tmp_path)
    (root / "specs" / "001-login" / "spec.md").write_text(
        f"# {'h' * 400}\nheadword here\n", encoding="utf-8"
    )
    res = search_payload("headword", None, root, "root")
    assert len(res["hits"]) == 1
    assert len(res["hits"][0]["heading"]) <= 300


def test_gap4_oversized_file_is_skipped(tmp_path: Path) -> None:
    root = build_project(tmp_path)
    filler = "a" * (MAX_FILE_BYTES + 10)
    (root / "specs" / "001-login" / "spec.md").write_text(
        f"{filler}\nbigword here\n", encoding="utf-8"
    )
    res = search_payload("bigword", None, root, "root")
    assert res["hits"] == []


def test_gap4_early_stop_keeps_kind_order(tmp_path: Path) -> None:
    root = build_project(tmp_path)
    for feature in ("001-login", "002-pay"):
        for name in ("spec.md", "plan.md", "tasks.md"):
            lines = [f"# {feature} {name}"] + [f"manyword {i}" for i in range(6)]
            (root / "specs" / feature / name).write_text(
                "\n".join(lines) + "\n", encoding="utf-8"
            )
    res = search_payload("manyword", None, root, "root")
    assert len(res["hits"]) == SEARCH_LIMIT == 20
    assert res["truncated"] is True
    order = [DOC_KINDS.index(hit["kind"]) for hit in res["hits"]]
    assert order == sorted(order)
    assert res["hits"][0]["kind"] == "spec"


def test_gap4_reference_hits_read_only_first_line(tmp_path: Path) -> None:
    root = build_project(tmp_path)
    (root / "specs" / "001-login" / "spec.md").write_text(
        "# 001-login spec\nfiller\nfiller\nfiller\n[NEEDS CLARIFICATION] latemark\n",
        encoding="utf-8",
    )
    res = search_payload("001", None, root, "root")
    spec_hits = [hit for hit in res["hits"] if hit["path"].endswith("spec.md")]
    assert len(spec_hits) == 1
    assert spec_hits[0]["line"] == 1
    assert spec_hits[0]["fragment"] == "# 001-login spec"
    assert spec_hits[0]["open_question"] is False


def test_gap4_empty_file_yields_no_reference_hit(tmp_path: Path) -> None:
    root = build_project(tmp_path)
    (root / "specs" / "001-login" / "plan.md").write_text("", encoding="utf-8")
    res = search_payload("001", None, root, "root")
    assert not any(hit["path"].endswith("plan.md") for hit in res["hits"])
    assert any(hit["path"].endswith("spec.md") for hit in res["hits"])


def test_gap4_fragment_window_around_first_match(tmp_path: Path) -> None:
    root = build_project(tmp_path)
    (root / "specs" / "001-login" / "spec.md").write_text(
        f"# 001-login spec\n{'x' * 350} targetword\n", encoding="utf-8"
    )
    res = search_payload("targetword", None, root, "root")
    assert len(res["hits"]) == 1
    fragment = res["hits"][0]["fragment"]
    assert len(fragment) <= 300
    assert "targetword" in fragment


def test_gap4_bom_is_stripped_from_heading_and_fragment(tmp_path: Path) -> None:
    root = build_project(tmp_path)
    (root / "specs" / "001-login" / "spec.md").write_text(
        "\ufeff# Title\nbomword here\n", encoding="utf-8"
    )
    res = search_payload("001", None, root, "root")
    spec_hits = [hit for hit in res["hits"] if hit["path"].endswith("spec.md")]
    assert len(spec_hits) == 1
    assert spec_hits[0]["heading"] == "Title"
    assert "\ufeff" not in spec_hits[0]["fragment"]
    assert spec_hits[0]["fragment"] == "# Title"


def test_gap5_symlinked_contracts_dir_outside_project_ignored(tmp_path: Path) -> None:
    root = build_project(tmp_path)
    outside = tmp_path.parent / f"outside-contracts-{tmp_path.name}"
    (outside / "api.md").parent.mkdir(parents=True, exist_ok=True)
    (outside / "api.md").write_text("# api\noutsidecontractword\n", encoding="utf-8")
    contracts = root / "specs" / "001-login" / "contracts"
    shutil.rmtree(contracts)
    try:
        contracts.symlink_to(outside, target_is_directory=True)
    except OSError:
        pytest.skip("symlinks cannot be created on this filesystem")
    res = search_payload("outsidecontractword", None, root, "root")
    assert res["hits"] == []
    assert not any("001-login/contracts" in hit["path"] for hit in res["hits"])


def test_gap5_symlinked_contracts_dir_inside_project_still_searched(
    tmp_path: Path,
) -> None:
    root = build_project(tmp_path)
    shared = root / "shared-contracts"
    shared.mkdir()
    (shared / "api.md").write_text("# api\ninsidecontractword\n", encoding="utf-8")
    contracts = root / "specs" / "002-pay" / "contracts"
    shutil.rmtree(contracts)
    try:
        contracts.symlink_to(shared, target_is_directory=True)
    except OSError:
        pytest.skip("symlinks cannot be created on this filesystem")
    res = search_payload("insidecontractword", None, root, "root")
    assert len(res["hits"]) == 1
    assert res["hits"][0]["kind"] == "contract"
    assert "shared-contracts" in res["hits"][0]["path"]


def test_unresolved_project_path_still_searched(tmp_path: Path) -> None:
    """GAP: search_payload resolves project_path itself — an alias symlink must work."""
    root = build_project(tmp_path)
    alias = tmp_path.parent / f"alias-{tmp_path.name}"
    try:
        alias.symlink_to(root, target_is_directory=True)
    except OSError:
        pytest.skip("symlinks cannot be created on this filesystem")
    (root / "specs" / "001-login" / "spec.md").write_text(
        "# 001-login spec\nsomeword here\n", encoding="utf-8"
    )
    res = search_payload("someword", None, alias, "root")
    assert len(res["hits"]) == 1
    assert res["hits"][0]["fragment"] == "someword here"


def test_gap3_alias_feature_dir_yields_each_document_once(tmp_path: Path) -> None:
    """GAP-3: two names resolving to one directory are deduplicated."""
    root = build_project(tmp_path)
    feature = root / "specs" / "001-login"
    docs = [
        "spec.md",
        "plan.md",
        "tasks.md",
        "contracts/api.md",
        "checklists/requirements.md",
    ]
    for rel in docs:
        path = feature / rel
        path.write_text(f"{path.read_text(encoding='utf-8')}dupword here\n", encoding="utf-8")
    alias = root / "specs" / "001-alias"
    try:
        alias.symlink_to(feature, target_is_directory=True)
    except OSError:
        pytest.skip("symlinks cannot be created on this filesystem")
    word_res = search_payload("dupword", None, root, "root")
    feature_hits = [hit for hit in word_res["hits"] if hit["feature"] == "001-login"]
    paths = [hit["path"] for hit in feature_hits]
    assert len(paths) == 5
    assert len(set(paths)) == 5
    ref_res = search_payload("001-alias", None, root, "root")
    ref_paths = [hit["path"] for hit in ref_res["hits"]]
    assert len(ref_paths) == 5
    assert len(set(ref_paths)) == 5
    assert all(hit["feature"] == "001-login" for hit in ref_res["hits"])


def test_constitution_kind_filter_returns_constitution_hit(tmp_path: Path) -> None:
    root = build_project(tmp_path)
    (root / ".specify" / "memory" / "constitution.md").write_text(
        "# constitution\nlawword only here\n", encoding="utf-8"
    )
    res = search_payload("lawword", "constitution", root, "root")
    assert len(res["hits"]) == 1
    hit = res["hits"][0]
    assert hit["feature"] == ""
    assert hit["path"] == ".specify/memory/constitution.md"
    assert hit["kind"] == "constitution"


def test_heading_empty_when_no_heading_above_match(tmp_path: Path) -> None:
    root = build_project(tmp_path)
    (root / "specs" / "001-login" / "spec.md").write_text(
        "plainword first line without heading\n", encoding="utf-8"
    )
    res = search_payload("plainword", None, root, "root")
    assert len(res["hits"]) == 1
    assert res["hits"][0]["heading"] == ""


@pytest.mark.parametrize(
    "kind, rel",
    [
        ("spec", "spec.md"),
        ("plan", "plan.md"),
        ("tasks", "tasks.md"),
        ("contract", "contracts/api.md"),
        ("checklist", "checklists/requirements.md"),
    ],
)
def test_kind_filter_returns_only_matching_document(
    tmp_path: Path, kind: str, rel: str
) -> None:
    root = build_project(tmp_path)
    word = f"kw{kind}"
    (root / "specs" / "001-login" / rel).write_text(
        f"# {rel}\n{word} here\n", encoding="utf-8"
    )
    res = search_payload(word, kind, root, "root")
    assert len(res["hits"]) == 1
    assert res["hits"][0]["path"] == f"specs/001-login/{rel}"
    assert res["hits"][0]["kind"] == kind
