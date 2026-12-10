"""Unit tests for src/specserver/queue.py queue_payload (spec 004, T006-T007)."""

from pathlib import Path

import pytest

from specserver.queue import queue_payload

SETUP = [
    "## Phase 1: Setup (Shared Infrastructure)",
    "",
    "- [x] T001 Create project structure in src/app.py",
    "- [ ] T002 [P] Configure linting in tools/lint.py",
]
FOUNDATIONAL = [
    "## Phase 2: Foundational (Blocking Prerequisites)",
    "",
    "- [x] T003 Setup database schema in db/schema.sql",
]
US1 = [
    "## Phase 3: User Story 1 - Вход по паролю (Priority: P1) 🎯 MVP",
    "",
    "### Tests for User Story 1 (OPTIONAL - only if tests requested) ⚠️",
    "",
    "- [ ] T004 [P] [US1] Unit test in tests/unit/test_login.py",
    "",
    "### Implementation for User Story 1",
    "",
    "- [ ] T005 [US1] Implement login in src/login.py",
]
US2 = [
    "## Phase 4: User Story 2 - Восстановление доступа (Priority: P2)",
    "",
    "- [ ] T006 [US2] Draft recovery email in docs/email.md",
]

TASKS_MAIN = ["# Tasks: Демо фича", ""] + SETUP + FOUNDATIONAL + US1 + US2

TASKS_BARE_SETUP = [
    "# Tasks: Фича без заголовков",
    "",
    "- [ ] T001 Draft plan in docs/plan.md",
    "",
    "## Phase 1: Setup (Shared Infrastructure)",
    "",
    "- [ ] T002 Create project structure",
]

TASKS_SUBHEADING = [
    "# Tasks: Подзаголовки не фазы",
    "",
    "## Phase 1: Setup (Shared Infrastructure)",
    "",
    "- [ ] T001 Create project structure",
    "",
    "### Tests for User Story 1 (OPTIONAL - only if tests requested) ⚠️",
    "",
    "- [ ] T002 [P] [US1] Unit test in tests/unit/test_login.py",
]

TASKS_ALL_DONE = [
    "# Tasks: Всё отмечено",
    "",
    "## Phase 1: Setup (Shared Infrastructure)",
    "",
    "- [x] T001 Create project structure",
    "## Phase 4: User Story 2 - Восстановление доступа (Priority: P2)",
    "",
    "- [x] T006 [US2] Draft recovery email in docs/email.md",
]


def write_tasks(base: Path, lines: list[str]) -> None:
    base.mkdir(parents=True)
    (base / "tasks.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def build_feature(root: Path, name: str = "001-demo", lines: list[str] | None = None) -> Path:
    write_tasks(root / "specs" / name, TASKS_MAIN if lines is None else lines)
    return root.resolve()


def queue(feature: str | None, root: Path, project_name: str = "root") -> dict:
    return queue_payload(feature, root, project_name)


def ids(answer: dict) -> list[str]:
    return [task["id"] for task in answer["tasks"] + answer["parallel"]]


# T006 [US1] SC-001 — одна открытая задача подготовки


def test_open_setup_task_is_the_whole_queue(tmp_path: Path) -> None:
    root = build_feature(tmp_path)
    res = queue("001", root)
    assert res["kind"] == "next_tasks"
    assert res["checkpoint"]["id"] == "setup", "queue leans on the open setup phase"
    assert ids(res) == ["T002"], "SC-001: only the open setup task, no story tasks"
    assert res["done"] is False and res["message"] == ""


# T006 [US1] SC-002 — закрытые ранние фазы, очередь первой незакрытой истории


def _close_setup_and_foundational(tmp_path: Path, name: str = "001-demo") -> Path:
    lines = ["# Tasks", ""] + [line.replace("- [ ] T002", "- [x] T002") for line in TASKS_MAIN]
    return build_feature(tmp_path, name, lines)


def test_early_phases_closed_queue_is_first_open_story(tmp_path: Path) -> None:
    root = _close_setup_and_foundational(tmp_path)
    res = queue("001", root)
    assert res["checkpoint"]["id"] == "US1", "first unclosed story heads the queue"
    assert sorted(ids(res)) == ["T004", "T005"], "SC-002: story 1 tasks only"
    assert "T006" not in ids(res), "later story stays out of the queue"


def test_marked_task_inside_open_story_is_skipped(tmp_path: Path) -> None:
    lines = [
        line.replace("- [ ] T002", "- [x] T002").replace("- [ ] T004", "- [x] T004")
        for line in ["# Tasks", ""] + SETUP + FOUNDATIONAL + US1 + US2
    ]
    root = build_feature(tmp_path, lines=lines)
    res = queue("001", root)
    assert ids(res) == ["T005"], "marked task inside an open story is not queued"


def test_plain_phase_id_falls_back_to_phase_number(tmp_path: Path) -> None:
    lines = [
        "# Tasks: Фаза без истории",
        "",
        "## Phase 5: Polish",
        "",
        "- [ ] T001 Documentation updates in docs/",
        "- [ ] T002 [P] Code cleanup in src/util.py",
    ]
    root = build_feature(tmp_path, lines=lines)
    res = queue("001", root)
    assert res["checkpoint"]["id"] == "phase-5", "no story and no early prefix"
    assert ids(res) == ["T001", "T002"]
    assert all(task["phase"] == "phase-5" for task in res["tasks"] + res["parallel"])
    assert res["checkpoint"]["title"] == "Polish"


def test_tasks_md_without_phases_has_null_checkpoint(tmp_path: Path) -> None:
    root = build_feature(tmp_path, lines=["# Tasks: Пусто", ""])
    res = queue("001", root)
    assert res["checkpoint"] is None, "no phase headings, no checkpoint"
    assert res["tasks"] == [] and res["parallel"] == []
    assert res["done"] is True
    assert res["message"] == "открытых задач нет"


def test_missing_tasks_md_has_null_checkpoint(tmp_path: Path) -> None:
    base = tmp_path / "specs" / "001-demo"
    base.mkdir(parents=True)
    root = tmp_path.resolve()
    res = queue("001-demo", root)
    assert res["checkpoint"] is None
    assert res["tasks"] == [] and res["parallel"] == []
    assert res["done"] is True and res["message"] == "открытых задач нет"


# T006 [US1] SC-003 — [P]-задачи целиком в parallel


def test_parallel_tasks_landed_in_parallel_only(tmp_path: Path) -> None:
    root = _close_setup_and_foundational(tmp_path)
    res = queue("001", root)
    assert [task["id"] for task in res["parallel"]] == ["T004"], "SC-003: [P] in parallel"
    assert [task["id"] for task in res["tasks"]] == ["T005"]
    assert all(task["parallel"] is True for task in res["parallel"])
    assert all(task["parallel"] is False for task in res["tasks"])


# T006 [US1] FR-007, FR-008 — file и checkpoint


def test_file_field_is_first_path_or_empty(tmp_path: Path) -> None:
    root = _close_setup_and_foundational(tmp_path)
    res = queue("001", root)
    by_id = {task["id"]: task for task in res["tasks"] + res["parallel"]}
    assert by_id["T004"]["file"] == "tests/unit/test_login.py", "FR-007: path in file"
    assert by_id["T005"]["file"] == "src/login.py"
    for task in by_id.values():
        assert task["phase"] == "US1", "rows carry the queue phase id"


def test_task_without_file_path_has_empty_file(tmp_path: Path) -> None:
    lines = [
        "# Tasks: Задача без пути",
        "",
        "## Phase 1: Setup (Shared Infrastructure)",
        "",
        "- [ ] T001 Create project structure",
    ]
    root = build_feature(tmp_path, lines=lines)
    res = queue("001", root)
    assert ids(res) == ["T001"], "task is queued even without a file path"
    assert res["tasks"][0]["file"] == "", "FR-007: no path in text means empty file"
    assert res["tasks"][0]["text"] == "Create project structure"


def test_queue_tasks_keep_document_order(tmp_path: Path) -> None:
    lines = [
        "# Tasks: Порядок задач",
        "",
        "## Phase 3: User Story 1 - Очередь (Priority: P1)",
        "",
        "- [ ] T010 Later number earlier in the document in src/a.py",
        "- [ ] T002 [P] Lower number later in the document in src/b.py",
        "- [ ] T003 Non-parallel tail in src/c.py",
    ]
    root = build_feature(tmp_path, lines=lines)
    res = queue("001", root)
    assert [task["id"] for task in res["tasks"]] == ["T010", "T003"], "document order, not id order"
    assert [task["id"] for task in res["parallel"]] == ["T002"]


# GAP-4, cr-tests — русские подписи ранних фаз


def test_russian_setup_title_is_setup_phase(tmp_path: Path) -> None:
    lines = [
        "# Tasks: Русская подготовка",
        "",
        "## Phase 1: Подготовка",
        "",
        "- [ ] T001 Настроить проект в src/app.py",
        "",
        "## Phase 3: User Story 1 - Вход (Priority: P1)",
        "",
        "- [ ] T002 [P] [US1] Unit test in tests/unit/test_login.py",
    ]
    root = build_feature(tmp_path, lines=lines)
    res = queue("001", root)
    assert res["checkpoint"]["id"] == "setup", "Подготовка is the setup phase"
    assert res["checkpoint"]["title"] == "Подготовка"
    assert ids(res) == ["T001"], "open setup task holds the queue before stories"
    assert res["tasks"][0]["phase"] == "setup"


def test_russian_foundational_title_is_foundational_phase(tmp_path: Path) -> None:
    lines = [
        "# Tasks: Русский фундамент",
        "",
        "## Phase 1: Подготовка",
        "",
        "- [x] T001 Настроить проект в src/app.py",
        "## Phase 2: Фундамент (блокирующие предпосылки)",
        "",
        "- [ ] T002 Схема БД в db/schema.sql",
        "",
        "## Phase 3: User Story 1 - Вход (Priority: P1)",
        "",
        "- [ ] T003 [P] [US1] Unit test in tests/unit/test_login.py",
    ]
    root = build_feature(tmp_path, lines=lines)
    res = queue("001", root)
    assert res["checkpoint"]["id"] == "foundational", "Фундамент is the foundational phase"
    assert ids(res) == ["T002"], "foundational holds the queue before stories"
    assert "T003" not in ids(res)


# GAP-4, cr-tests — пустая фаза закрыта


def test_empty_early_phase_is_skipped(tmp_path: Path) -> None:
    lines = [
        "# Tasks: Пустая ранняя фаза",
        "",
        "## Phase 1: Setup (Shared Infrastructure)",
        "",
        "## Phase 3: User Story 1 - Вход (Priority: P1)",
        "",
        "- [ ] T004 [P] [US1] Unit test in tests/unit/test_login.py",
    ]
    root = build_feature(tmp_path, lines=lines)
    res = queue("001", root)
    assert res["checkpoint"]["id"] == "US1", "empty setup phase counts as closed"
    assert ids(res) == ["T004"]


def test_empty_story_phase_is_skipped(tmp_path: Path) -> None:
    lines = [
        "# Tasks: Пустая история",
        "",
        "## Phase 1: Setup (Shared Infrastructure)",
        "",
        "- [x] T001 Create project structure",
        "## Phase 2: Foundational (Blocking Prerequisites)",
        "",
        "## Phase 3: User Story 1 - Вход (Priority: P1)",
        "",
        "## Phase 4: User Story 2 - Восстановление доступа (Priority: P2)",
        "",
        "- [ ] T006 [US2] Draft recovery email in docs/email.md",
    ]
    root = build_feature(tmp_path, lines=lines)
    res = queue("001", root)
    assert res["checkpoint"]["id"] == "US2", "empty phases do not stop the queue"
    assert ids(res) == ["T006"]


# GAP-4, cr-tests — tasks.md как symlink наружу


def test_tasks_md_symlink_outside_treated_as_missing(tmp_path: Path) -> None:
    base = tmp_path / "specs" / "001-demo"
    base.mkdir(parents=True)
    outside = tmp_path.parent / f"outside-queue-{tmp_path.name}"
    outside.mkdir(exist_ok=True)
    link = base / "tasks.md"
    try:
        link.symlink_to(outside / "tasks.md")
    except OSError:
        pytest.skip("symlinks cannot be created on this filesystem")
    (outside / "tasks.md").write_text(
        "# Tasks: наружу\n\n- [ ] T001 Open task in src/app.py\n", encoding="utf-8"
    )
    root = tmp_path.resolve()
    res = queue("001-demo", root)
    assert res["checkpoint"] is None, "symlink outside the project is not read"
    assert res["tasks"] == [] and res["parallel"] == []
    assert res["done"] is True and res["message"] == "открытых задач нет"


def test_checkpoint_counts_done_and_total(tmp_path: Path) -> None:
    root = build_feature(tmp_path)
    res = queue("001", root)
    checkpoint = res["checkpoint"]
    assert checkpoint["done"] == 1 and checkpoint["total"] == 2, "FR-008"
    assert checkpoint["title"] == "Setup (Shared Infrastructure)"


# T006 [US1] все отмечены — done и последняя фаза


def test_all_done_reports_last_phase(tmp_path: Path) -> None:
    root = build_feature(tmp_path, lines=TASKS_ALL_DONE)
    res = queue("001", root)
    assert res["done"] is True
    assert res["tasks"] == [] and res["parallel"] == []
    assert res["checkpoint"]["id"] == "US2", "checkpoint is the last document phase"
    assert "US2" in res["message"], "message names the last passed phase"


# T006 [US1] границы — setup без заголовка, ### не фаза


def test_tasks_before_first_heading_are_setup(tmp_path: Path) -> None:
    root = build_feature(tmp_path, lines=TASKS_BARE_SETUP)
    res = queue("001", root)
    assert res["checkpoint"]["id"] == "setup"
    assert ids(res) == ["T001"], "tasks before any heading join setup"
    assert res["tasks"][0]["phase"] == "setup"


def test_subheading_does_not_start_a_phase(tmp_path: Path) -> None:
    root = build_feature(tmp_path, lines=TASKS_SUBHEADING)
    res = queue("001", root)
    assert res["checkpoint"]["id"] == "setup", "### must not close the setup phase"
    assert sorted(ids(res)) == ["T001", "T002"], "tasks under ### stay in setup"
    assert res["tasks"][0]["phase"] == "setup" and res["parallel"][0]["phase"] == "setup"


# T006 [US1] отказы явной фичи


def test_named_feature_returns_name_source(tmp_path: Path) -> None:
    root = build_feature(tmp_path)
    for token in ("001", "001-demo"):
        res = queue(token, root)
        assert res["source"] == "name" and res["branch"] == "", token
        assert res["feature"] == "001-demo"


@pytest.mark.parametrize(
    "token",
    ["abc", "001x", "004-missing", "9999-not-here"],
)
def test_bad_or_missing_feature_is_not_found(tmp_path: Path, token: str) -> None:
    root = build_feature(tmp_path)
    res = queue(token, root)
    assert res["error"] == "not_found", token
    assert token in res["message"], "message names the feature"


def test_two_dirs_same_number_named_feature_is_ambiguous(tmp_path: Path) -> None:
    write_tasks(tmp_path / "specs" / "004-pay", TASKS_MAIN)
    write_tasks(tmp_path / "specs" / "004-refund", TASKS_MAIN)
    root = tmp_path.resolve()
    res = queue("004", root)
    assert res["error"] == "ambiguous_feature"
    assert res["features"] == ["004-pay", "004-refund"]


# T007 [US2] — очередь по ветке, повтор без состояния


def _write_git(root: Path, head: str | None) -> None:
    (root / ".git").mkdir()
    if head is not None:
        (root / ".git" / "HEAD").write_text(head, encoding="utf-8")


def test_branch_feature_returns_branch_source(tmp_path: Path) -> None:
    root = build_feature(tmp_path, "004-next-tasks")
    _write_git(root, "ref: refs/heads/004-next-tasks\n")
    res = queue(None, root)
    assert res["source"] == "branch"
    assert res["branch"] == "004-next-tasks" and res["feature"] == "004-next-tasks"
    assert ids(res) == ["T002"], "same queue as the named feature"


def test_two_calls_without_state_return_same_queue(tmp_path: Path) -> None:
    root = build_feature(tmp_path, "004-next-tasks")
    _write_git(root, "ref: refs/heads/004-next-tasks\n")
    first = queue(None, root)
    second = queue(None, root)
    assert first == second, "FR-009, US2 scenario 3: no state between calls"


# T007 [US2] GAP-1 — ветка 004-next-tasks-fix при каталоге 004-next-tasks


def test_branch_number_longer_than_dir_name_resolves(tmp_path: Path) -> None:
    root = build_feature(tmp_path, "004-next-tasks")
    _write_git(root, "ref: refs/heads/004-next-tasks-fix\n")
    res = queue(None, root)
    assert res["feature"] == "004-next-tasks", "GAP-1: sole dir with the number wins"
    assert res["branch"] == "004-next-tasks-fix" and res["source"] == "branch"


def _two_number_dirs(root_dir: Path) -> Path:
    write_tasks(root_dir / "specs" / "004-pay", TASKS_MAIN)
    write_tasks(root_dir / "specs" / "004-refund", TASKS_MAIN)
    return root_dir.resolve()


def test_branch_exact_name_match_resolves(tmp_path: Path) -> None:
    root = _two_number_dirs(tmp_path)
    _write_git(root, "ref: refs/heads/004-pay\n")
    res = queue(None, root)
    assert res["feature"] == "004-pay", "exact branch name beats ambiguity"


def test_branch_without_exact_match_is_ambiguous(tmp_path: Path) -> None:
    root = _two_number_dirs(tmp_path)
    _write_git(root, "ref: refs/heads/004-other\n")
    res = queue(None, root)
    assert res["error"] == "ambiguous_feature"
    assert res["features"] == ["004-pay", "004-refund"]


def test_branch_number_without_dirs_is_not_feature(tmp_path: Path) -> None:
    root = build_feature(tmp_path, "005-demo")
    _write_git(root, "ref: refs/heads/004-next-tasks\n")
    res = queue(None, root)
    assert res["error"] == "feature_required"
    assert res["reason"] == "branch_not_feature", "GAP-1: no dir with the number"
    assert "004-next-tasks" in res["message"]


# T007 [US2] — отказы чтения ветки


def test_missing_git_head_requires_feature(tmp_path: Path) -> None:
    root = build_feature(tmp_path)
    res = queue(None, root)
    assert res["error"] == "feature_required" and res["reason"] == "no_branch"


def test_detached_head_requires_feature(tmp_path: Path) -> None:
    root = build_feature(tmp_path, "004-next-tasks")
    _write_git(root, "a1b2c3d4e5f6a7b8c9d0e1f2a3b4c5d6e7f8a9b0\n")
    res = queue(None, root)
    assert res["error"] == "feature_required"
    assert res["reason"] == "branch_unreadable", "detached HEAD is not a ref"


def test_main_branch_requires_feature(tmp_path: Path) -> None:
    root = build_feature(tmp_path)
    _write_git(root, "ref: refs/heads/main\n")
    res = queue(None, root)
    assert res["error"] == "feature_required"
    assert res["reason"] == "branch_not_feature"
    assert "main" in res["message"]


def test_branch_with_slash_requires_feature(tmp_path: Path) -> None:
    root = build_feature(tmp_path)
    _write_git(root, "ref: refs/heads/feat/004-pay\n")
    res = queue(None, root)
    assert res["error"] == "feature_required"
    assert res["reason"] == "branch_not_feature"
    assert "feat/004-pay" in res["message"]


def test_git_file_instead_of_dir_requires_feature(tmp_path: Path) -> None:
    root = build_feature(tmp_path)
    (root / ".git").write_text("gitdir: elsewhere\n", encoding="utf-8")
    res = queue(None, root)
    assert res["error"] == "feature_required", "code treats a .git file as no_branch"
    assert res["reason"] == "no_branch"


def test_git_symlink_outside_requires_feature(tmp_path: Path) -> None:
    root = build_feature(tmp_path)
    outside = tmp_path.parent / f"outside-queue-{tmp_path.name}"
    outside.mkdir(exist_ok=True)
    try:
        (root / ".git").symlink_to(outside, target_is_directory=True)
    except OSError:
        pytest.skip("symlinks cannot be created on this filesystem")
    res = queue(None, root)
    assert res["error"] == "feature_required", "symlink outside the project is unreadable"
    assert res["reason"] == "no_branch"


# T007 [US2] GAP-2, GAP-3 — нечитаемый HEAD и имя ветки в тексте отказа


def test_head_symlink_outside_is_branch_unreadable(tmp_path: Path) -> None:
    root = build_feature(tmp_path)
    _write_git(root, None)
    outside = tmp_path.parent / f"outside-queue-{tmp_path.name}"
    outside.mkdir(exist_ok=True)
    head = outside / "HEAD"
    head.write_text("ref: refs/heads/004-pay\n", encoding="utf-8")
    try:
        (root / ".git" / "HEAD").symlink_to(head)
    except OSError:
        pytest.skip("symlinks cannot be created on this filesystem")
    res = queue(None, root)
    assert res["error"] == "feature_required", "HEAD outside the project is not read"
    assert res["reason"] == "branch_unreadable", "existing but unreadable HEAD is not no_branch"
    assert "message" in res


def test_branch_name_control_chars_cleaned_in_message(tmp_path: Path) -> None:
    root = build_feature(tmp_path)
    _write_git(root, "ref: refs/heads/004-pa\x00y\x1bz\n")
    res = queue(None, root)
    assert res["error"] == "feature_required"
    assert res["reason"] == "branch_not_feature"
    assert res["message"] == "назовите фичу: ветка 004-payz не называет фичу", (
        "GAP-2: ESC and NUL are stripped from the failure text"
    )


def test_lone_cr_in_head_cuts_the_branch_line(tmp_path: Path) -> None:
    root = build_feature(tmp_path)
    _write_git(root, "ref: refs/heads/004-pay\rmore\n")
    res = queue(None, root)
    assert res["error"] == "feature_required"
    assert res["reason"] == "branch_unreadable", "lone CR becomes a line break when read"


def test_branch_name_over_limit_truncated_in_message(tmp_path: Path) -> None:
    root = build_feature(tmp_path)
    long_name = "004-" + "a" * 246
    _write_git(root, f"ref: refs/heads/{long_name}\n")
    res = queue(None, root)
    assert res["error"] == "feature_required"
    assert res["reason"] == "branch_not_feature"
    capped = "004-" + "a" * 196
    assert res["message"] == f"назовите фичу: ветка {capped} не называет фичу", (
        "GAP-2: the branch name in the message is capped at 200 characters"
    )
