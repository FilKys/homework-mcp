"""Unit tests for src/specserver/pack.py pack_payload (spec 003, T008-T009)."""

import time
from pathlib import Path

import pytest

from specserver.pack import _RELATED_LIMIT, OUTLINE_LIMIT, pack_payload

SPEC_001 = [
    "# Feature Specification: Демо фича",
    "",
    "## User Scenarios & Testing *(mandatory)*",
    "",
    "### User Story 1 - Вход по паролю (Priority: P1)",
    "",
    "Агент входит одним шагом.",
    "",
    "**Why this priority**: Основа, включая FR-002.",
    "",
    "**Independent Test**: Одним шагом, проверка SC-001.",
    "",
    "**Acceptance Scenarios**:",
    "",
    "1. **Given** пользователь без сессии, **When** он вводит пароль, **Then** открывается вход.",
    "2. **Given** повтор, **When** он повторяет вход, "
    "**Then** первая часть, **Then** вторая часть.",
    "",
    "#### Детали реализации",
    "",
    "3. **Given** после заголовка, **When** вход, **Then** разбор жив.",
    "",
    "---",
    "",
    "### User Story 2 - Восстановление доступа",
    "",
    "**Why this priority**: Дополняет вход по FR-009.",
    "",
    "**Independent Test**: Проверка FR-009.",
    "",
    "**Acceptance Scenarios**:",
    "",
    "1. **Given** пользователь забыл пароль, **When** он открывает письмо, "
    "**Then** доступ восстанавливается.",
    "2. **Given** ссылка истекла, **Then** приходит новая ссылка.",
    "",
    "---",
    "",
    "### Edge Cases",
    "",
    "- US1: неверный пароль трижды — блокировка.",
    "- Вход по паролю при разрыве сети.",
    "- Восстановление доступа при истёкшей ссылке.",
    "- US2: письмо не пришло — повторная отправка.",
    "- Сеть недоступна — повторить позже.",
    "",
    "## Requirements *(mandatory)*",
    "",
    "### Functional Requirements",
    "",
    "- **FR-001**: Проект уже выбран [US1].",
    "- **FR-002**: Пароль хранится безопасно.",
    "- **FR-003**: Восстановление идёт по письму.",
    "",
    "## Success Criteria *(mandatory)*",
    "",
    "### Measurable Outcomes",
    "",
    "- **SC-001**: Вход работает за один шаг.",
    "- **SC-002**: Восстановление завершается за пять минут.",
    "",
    "[NEEDS CLARIFICATION] где хранится пароль?",
]

PLAN_001 = [
    "# Plan: Демо фича",
    "",
]

TASKS_001 = [
    "# Tasks: Демо фича",
    "",
    "## Format: `[ID] [P?] [Story] Description`",
    "",
    "- [x] T001 [US1] Implement login in src/auth/login.py",
    "- [ ] T002 [P] [US1] [US9] Write test in tests/test_login.py and 3.12 e.g.",
    "- [x] T003 [US1] Unify flows everywhere",
    "- [ ] T004 [US2] Draft recovery email in docs/email.md",
    "- [ ] T005 [US2] Check FR-009 in docs/check.md",
    "- [ ] plain unchecked line without identifier",
    "- [ ] T006 Document flows in docs/flows.md",
    "",
    "[NEEDS CLARIFICATION: какой почтовый сервис?]",
]

SPEC_BARE = [
    "# Feature Specification: Одиночка",
    "",
    "## User Scenarios & Testing *(mandatory)*",
    "",
    "### User Story 1 - Одинокая история (Priority: P1)",
    "",
    "**Why this priority**: Только FR-001.",
    "",
    "**Independent Test**: Проверка FR-001.",
    "",
    "**Acceptance Scenarios**:",
    "",
    "1. **Given** пустой проект, **When** агент зовёт историю, **Then** задач нет.",
    "",
    "---",
    "",
    "## Edge Cases",
    "",
    "- Одинокий случай без привязки.",
    "",
    "## Requirements *(mandatory)*",
    "",
    "- **FR-001**: Требование одиночки.",
    "",
    "[NEEDS CLARIFICATION] где план?",
]

SPEC_MIXED_EDGES = [
    "# Feature Specification: Смешанные границы",
    "",
    "## User Scenarios & Testing *(mandatory)*",
    "",
    "### User Story 1 - Единственная история (Priority: P1)",
    "",
    "**Why this priority**: Один раздел.",
    "",
    "**Independent Test**: Один шаг.",
    "",
    "**Acceptance Scenarios**:",
    "",
    "1. **Given** пусто, **When** вход, **Then** ок.",
    "",
    "### Edge Cases",
    "",
    "- Первый случай из раздела третьего уровня.",
    "",
    "## Edge Cases",
    "",
    "- Второй случай из раздела второго уровня.",
    "",
    "## Requirements *(mandatory)*",
    "",
    "- **FR-001**: Единственное требование.",
]


def write_docs(base: Path, docs: dict[str, list[str]]) -> None:
    for name, lines in docs.items():
        (base / name).write_text("\n".join(lines) + "\n", encoding="utf-8")


def build_project(root: Path) -> Path:
    """Feature 001-demo with two stories plus bare neighbor 002-bare."""
    demo = root / "specs" / "001-demo"
    demo.mkdir(parents=True)
    write_docs(demo, {"spec.md": SPEC_001, "plan.md": PLAN_001, "tasks.md": TASKS_001})
    bare = root / "specs" / "002-bare"
    bare.mkdir(parents=True)
    write_docs(bare, {"spec.md": SPEC_BARE})
    return root.resolve()


def tree_snapshot(root: Path) -> set[str]:
    return {str(p.relative_to(root)) for p in root.rglob("*")}


def outline(project: Path, feature: str = "001") -> dict:
    return pack_payload(feature, None, None, None, None, project, "root")


def pack(project: Path, feature: str = "001", **refs: str) -> dict:
    """pack_payload with only the named refs filled, others unset."""
    return pack_payload(
        feature,
        refs.get("story"),
        refs.get("requirement"),
        refs.get("criterion"),
        refs.get("task"),
        project,
        "root",
    )


def no_leaf_wrapping(res: dict) -> bool:
    """True if no story pack inside the answer carries project/feature/kind."""
    for key in ("story", "related_stories"):
        items = (
            res.get(key, [])
            if isinstance(res.get(key), list)
            else [res.get(key)]
        )
        for leaf in items:
            if isinstance(leaf, dict) and {"project", "feature", "kind"} & set(leaf):
                return False
    return True


STORY_KEYS = {
    "id",
    "title",
    "priority",
    "description",
    "why",
    "independent_test",
    "scenarios",
    "edge_cases",
    "requirements",
    "success_criteria",
    "tasks",
    "missing_refs",
}

TASK_KEYS = {"id", "done", "parallel", "file", "stories", "text"}


# T008 [US1] Оглавление


def test_outline_by_number_and_full_name(tmp_path: Path) -> None:
    root = build_project(tmp_path)
    spec_line = SPEC_001.index("[NEEDS CLARIFICATION] где хранится пароль?") + 1
    tasks_line = TASKS_001.index("[NEEDS CLARIFICATION: какой почтовый сервис?]") + 1
    expected_questions = [
        {
            "path": "specs/001-demo/spec.md",
            "line": spec_line,
            "text": "[NEEDS CLARIFICATION] где хранится пароль?",
        },
        {
            "path": "specs/001-demo/tasks.md",
            "line": tasks_line,
            "text": "[NEEDS CLARIFICATION: какой почтовый сервис?]",
        },
    ]
    # Документ задаёт порядок историй; требования и критерии сравниваем
    # сортированными по id — порядок их перечня контрактом не зафиксирован.
    expected_requirements = sorted(
        (
            {"id": "FR-001", "text": "Проект уже выбран [US1]."},
            {"id": "FR-002", "text": "Пароль хранится безопасно."},
            {"id": "FR-003", "text": "Восстановление идёт по письму."},
        ),
        key=lambda item: item["id"],
    )
    expected_criteria = sorted(
        (
            {"id": "SC-001", "text": "Вход работает за один шаг."},
            {"id": "SC-002", "text": "Восстановление завершается за пять минут."},
        ),
        key=lambda item: item["id"],
    )
    for token in ("001", "001-demo"):
        res = outline(root, token)
        assert res["project"] == "root", f"token {token}: wrong project"
        assert res["feature"] == "001-demo", f"token {token}: wrong feature"
        assert res["kind"] == "outline", f"token {token}: wrong kind"
        assert res["stories"] == [
            {"id": "US1", "title": "Вход по паролю", "priority": "P1"},
            {"id": "US2", "title": "Восстановление доступа", "priority": ""},
        ], f"token {token}: wrong stories"
        assert sorted(
            res["requirements"], key=lambda item: item["id"]
        ) == expected_requirements, f"token {token}: wrong requirements"
        assert sorted(
            res["success_criteria"], key=lambda item: item["id"]
        ) == expected_criteria, f"token {token}: wrong criteria"
        assert res["open_tasks"] == 5, (
            f"token {token}: open checkboxes T002, T004, T005, plain, T006 = 5"
        )
        assert res["open_questions"] == expected_questions, (
            f"token {token}: open questions from spec.md and tasks.md"
        )
        assert res["truncated"] is False, f"token {token}: under limit is not truncated"
        assert set(res) == {
            "project",
            "feature",
            "kind",
            "stories",
            "requirements",
            "success_criteria",
            "open_tasks",
            "open_questions",
            "truncated",
        }, f"token {token}: unexpected outline keys: {sorted(res)}"
        assert all(
            set(story) == {"id", "title", "priority"} for story in res["stories"]
        ), f"token {token}: outline stories must not carry scenario keys"


def test_outline_unknown_feature_not_found(tmp_path: Path) -> None:
    root = build_project(tmp_path)
    res = outline(root, "999")
    assert res["error"] == "not_found", "unknown feature must be not_found"
    assert "999" in res["message"], "message must name the missing feature"


def test_outline_feature_without_plan_and_tasks(tmp_path: Path) -> None:
    root = build_project(tmp_path)
    bare_line = SPEC_BARE.index("[NEEDS CLARIFICATION] где план?") + 1
    res = outline(root, "002")
    assert res["feature"] == "002-bare", "bare neighbor must resolve"
    assert res["open_tasks"] == 0, "no tasks.md means zero open tasks"
    assert res["open_questions"] == [
        {
            "path": "specs/002-bare/spec.md",
            "line": bare_line,
            "text": "[NEEDS CLARIFICATION] где план?",
        }
    ], "open questions come from spec.md only"
    assert all(
        q["path"].endswith("spec.md") for q in res["open_questions"]
    ), "no questions from missing plan.md/tasks.md"


def test_open_questions_capped_at_twenty_and_truncated(tmp_path: Path) -> None:
    root = build_project(tmp_path)
    many = root / "specs" / "010-many"
    many.mkdir(parents=True)
    spec = ["# Feature Specification: Много вопросов"]
    spec += [f"[NEEDS CLARIFICATION] вопрос {i}" for i in range(25)]
    write_docs(many, {"spec.md": spec, "tasks.md": ["# Tasks"]})
    res = outline(root, "010")
    assert len(res["open_questions"]) == OUTLINE_LIMIT == 20, "cap is 20 questions"
    assert res["truncated"] is True, "25 questions must set truncated"
    assert all(
        q["path"] == "specs/010-many/spec.md" for q in res["open_questions"]
    ), "cap reached on spec.md before tasks.md"
    assert res["open_questions"][0]["line"] == 2, "first question on line 2"


@pytest.mark.parametrize("token", ["", ".", "..", "../src", "src"])
def test_feature_token_not_of_feature_shape(tmp_path: Path, token: str) -> None:
    root = build_project(tmp_path)
    res = pack(root, feature=token)
    assert res["error"] == "not_found", f"{token!r}: token not of feature shape"
    assert "фича не найдена" in res["message"], f"{token!r}: message names the problem"
    assert set(res) == {"error", "message"}, f"{token!r}: no content on failure"


def test_ambiguous_feature_number(tmp_path: Path) -> None:
    root = build_project(tmp_path)
    for name in ("005-a", "005-b"):
        directory = root / "specs" / name
        directory.mkdir()
        write_docs(directory, {"spec.md": ["# x"]})
    res = pack(root, feature="005")
    assert res["error"] == "ambiguous_feature", "two dirs with one number are ambiguous"
    assert res["features"] == ["005-a", "005-b"], "both catalog names reported"


# T009 [US2] Один рабочий кусок: пакет истории


def test_story_pack_full_shape(tmp_path: Path) -> None:
    root = build_project(tmp_path)
    res = pack(root, story="US1")
    assert res["project"] == "root", "project echoed"
    assert res["feature"] == "001-demo", "feature echoed"
    assert res["kind"] == "story", "story ref gives kind story"
    assert set(res) == {"project", "feature", "kind", "story"}, "exact response keys"
    story = res["story"]
    assert set(story) == STORY_KEYS, f"unexpected story keys: {sorted(story)}"
    assert story["id"] == "US1" and story["priority"] == "P1", "story identity"
    assert story["title"] == "Вход по паролю", "story title"
    assert story["description"] == "Агент входит одним шагом.", (
        "description is the paragraphs between the heading and Why"
    )
    assert story["why"] == "Основа, включая FR-002.", "why text"
    assert story["independent_test"] == "Одним шагом, проверка SC-001.", (
        "independent test text"
    )
    assert story["scenarios"] == [
        {
            "given": "пользователь без сессии,",
            "when": "он вводит пароль,",
            "then": "открывается вход.",
        },
        {
            "given": "повтор,",
            "when": "он повторяет вход,",
            "then": "первая часть, вторая часть.",
        },
        {
            "given": "после заголовка,",
            "when": "вход,",
            "then": "разбор жив.",
        },
    ], "US1 scenarios with given/when/then parts"
    assert story["edge_cases"] == [
        "US1: неверный пароль трижды — блокировка.",
        "Вход по паролю при разрыве сети.",
        "Сеть недоступна — повторить позже.",
    ], "own edges by label and title plus the common case"
    assert story["requirements"] == [
        {"id": "FR-002", "text": "Пароль хранится безопасно."}
    ], "requirement referenced from the story why"
    assert story["success_criteria"] == [
        {"id": "SC-001", "text": "Вход работает за один шаг."}
    ], "criterion referenced from the independent test"
    assert [task["id"] for task in story["tasks"]] == ["T001", "T002", "T003"], (
        "tasks labeled [US1]"
    )
    assert story["missing_refs"] == [], "no dangling numbers in US1"


def test_story_pack_tasks_fields(tmp_path: Path) -> None:
    root = build_project(tmp_path)
    res = pack(root, story="US1")
    by_id = {task["id"]: task for task in res["story"]["tasks"]}
    assert all(set(task) == TASK_KEYS for task in by_id.values()), (
        "exactly six task fields"
    )
    assert all("num" not in task for task in by_id.values()), "no internal num key"
    assert by_id["T001"] == {
        "id": "T001",
        "done": True,
        "parallel": False,
        "file": "src/auth/login.py",
        "stories": ["US1"],
        "text": "Implement login in src/auth/login.py",
    }, "done task with path and [US1]"
    assert by_id["T002"]["done"] is False, "open checkbox is not done"
    assert by_id["T002"]["parallel"] is True, "[P] marks the task parallel"
    assert by_id["T002"]["stories"] == ["US1", "US9"], (
        "all [USn] labels of the line, including unknown stories"
    )
    assert by_id["T002"]["file"] == "tests/test_login.py", (
        "first path in the text; 3.12 and e.g. are not file paths"
    )
    assert by_id["T002"]["text"] == "Write test in tests/test_login.py and 3.12 e.g.", (
        "text without the leading [P]/[USn] labels"
    )
    assert by_id["T003"]["file"] == "", "task line without a path has empty file"
    assert by_id["T003"]["text"] == "Unify flows everywhere", (
        "pathless task line still in the answer"
    )


def test_story_pack_missing_ref_does_not_substitute_neighbor(tmp_path: Path) -> None:
    root = build_project(tmp_path)
    res = pack(root, story="US2")
    story = res["story"]
    assert story["id"] == "US2", "second story resolved"
    assert story["priority"] == "", "heading without (Priority) gives empty priority"
    assert len(story["scenarios"]) == 2, "US2 has exactly its two scenarios"
    assert story["scenarios"][1]["when"] == "", "missing scenario part is empty"
    us1 = pack(root, story="US1")
    us1_parts = {
        part
        for scenario in us1["story"]["scenarios"]
        for part in scenario.values()
    }
    assert all(
        part not in us1_parts
        for scenario in story["scenarios"]
        for part in scenario.values()
    ), "zero US1 scenario parts in US2 pack"
    assert story["requirements"] == [], "FR-009 has no text"
    assert story["missing_refs"] == ["FR-009"], "dangling number reported"
    assert story["success_criteria"] == [], "US2 references no criteria"
    assert [task["id"] for task in story["tasks"]] == ["T004", "T005"], (
        "US2 tasks only"
    )
    assert story["edge_cases"] == [
        "Восстановление доступа при истёкшей ссылке.",
        "US2: письмо не пришло — повторная отправка.",
        "Сеть недоступна — повторить позже.",
    ], "own edges by title and label plus the common case"
    assert "Проект уже выбран" not in str(story["requirements"]), (
        "neighbor FR-001 not substituted"
    )
    assert "Пароль хранится безопасно" not in str(story["requirements"]), (
        "neighbor FR-002 not substituted"
    )
    assert "Восстановление идёт по письму" not in str(story["requirements"]), (
        "neighbor FR-003 not substituted"
    )


def test_story_without_tasks_returns_empty_list(tmp_path: Path) -> None:
    root = build_project(tmp_path)
    res = pack(root, feature="002-bare", story="US1")
    assert res["kind"] == "story", "story pack for bare feature"
    assert res["story"]["tasks"] == [], "no tasks.md means empty task list"
    assert res["story"]["requirements"] == [
        {"id": "FR-001", "text": "Требование одиночки."}
    ], "FR-001 referenced from why and independent test"
    assert res["story"]["edge_cases"] == ["Одинокий случай без привязки."], (
        "## Edge Cases section is recognized too"
    )


def test_edge_case_tied_to_other_story_is_excluded(tmp_path: Path) -> None:
    root = build_project(tmp_path)
    us1_edges = pack(root, story="US1")["story"]["edge_cases"]
    us2_edges = pack(root, story="US2")["story"]["edge_cases"]
    assert all("US2" not in case for case in us1_edges), (
        "case labeled with another story stays out of US1"
    )
    assert all("Восстановление доступа" not in case for case in us1_edges), (
        "case tied to US2 by title stays out of US1"
    )
    assert all("US1" not in case for case in us2_edges), (
        "case labeled with another story stays out of US2"
    )


def test_second_edge_section_of_other_level_missing(
    tmp_path: Path,
) -> None:
    """RED: contract recognizes the section by ## or ###; the second section is lost."""
    root = build_project(tmp_path)
    mixed = root / "specs" / "004-mixed"
    mixed.mkdir(parents=True)
    write_docs(mixed, {"spec.md": SPEC_MIXED_EDGES})
    res = pack(root, feature="004-mixed", story="US1")
    edges = res["story"]["edge_cases"]
    assert "Первый случай из раздела третьего уровня." in edges, (
        "### Edge Cases section recognized"
    )
    assert "Второй случай из раздела второго уровня." in edges, (
        "## Edge Cases section after ### is recognized too"
    )


# T009: related_stories требований и критериев


def test_requirement_related_by_label_in_item_text(tmp_path: Path) -> None:
    root = build_project(tmp_path)
    res = pack(root, requirement="FR-001")
    assert res["kind"] == "requirement", "requirement ref gives kind requirement"
    assert res["item"] == {"id": "FR-001", "text": "Проект уже выбран [US1]."}, (
        "exact requirement item"
    )
    assert [story["id"] for story in res["related_stories"]] == ["US1"], (
        "[US1] in the item text relates US1"
    )
    assert no_leaf_wrapping(res), "related story packs carry no project/feature/kind"


def test_requirement_related_by_story_text_only(tmp_path: Path) -> None:
    root = build_project(tmp_path)
    res = pack(root, requirement="FR-002")
    assert res["item"]["id"] == "FR-002", "FR-002 resolves"
    assert "[US" not in res["item"]["text"], "item text carries no label"
    assert [story["id"] for story in res["related_stories"]] == ["US1"], (
        "FR-002 is mentioned in the why of US1, whose text has no label"
    )


def test_requirement_without_relations_has_no_related_stories(
    tmp_path: Path,
) -> None:
    root = build_project(tmp_path)
    res = pack(root, requirement="FR-003")
    assert res["kind"] == "requirement", "FR-003 resolves"
    assert res["related_stories"] == [], "no story text mentions FR-003"


def test_criterion_related_by_story_text(tmp_path: Path) -> None:
    root = build_project(tmp_path)
    res = pack(root, criterion="SC-001")
    assert res["kind"] == "success_criterion", "criterion ref gives its own kind"
    assert res["item"] == {"id": "SC-001", "text": "Вход работает за один шаг."}, (
        "exact criterion item"
    )
    related = res["related_stories"]
    assert [story["id"] for story in related] == ["US1"], (
        "SC-001 is mentioned in the independent test of US1"
    )
    assert set(related[0]) == STORY_KEYS, "related stories are full story bodies"


def test_criterion_without_relations_has_no_related_stories(
    tmp_path: Path,
) -> None:
    root = build_project(tmp_path)
    res = pack(root, criterion="SC-002")
    assert res["related_stories"] == [], "no story text mentions SC-002"


# T009: пакет задачи


def test_task_pack_ignores_story_argument(tmp_path: Path) -> None:
    root = build_project(tmp_path)
    res = pack(root, story="US2", task="T003")
    assert res["kind"] == "task", "task wins over story"
    assert res["task"] == {
        "id": "T003",
        "done": True,
        "parallel": False,
        "file": "",
        "stories": ["US1"],
        "text": "Unify flows everywhere",
    }, "exactly the T003 line fields"
    assert [story["id"] for story in res["related_stories"]] == ["US1"], (
        "related stories come only from the line labels; story argument ignored"
    )
    assert res["requirements"] == [], "T003 text names no requirements"
    assert res["success_criteria"] == [], "T003 text names no criteria"
    assert res["missing_refs"] == [], "T003 text has no dangling numbers"
    assert no_leaf_wrapping(res), "related story packs carry no project/feature/kind"


def test_task_pack_requirements_and_missing_refs(tmp_path: Path) -> None:
    root = build_project(tmp_path)
    res = pack(root, task="T005")
    assert res["kind"] == "task", "T005 resolves"
    assert res["task"]["text"] == "Check FR-009 in docs/check.md", "exact task line"
    assert res["requirements"] == [], "FR-009 has no text"
    assert res["missing_refs"] == ["FR-009"], "dangling number from the task text"
    assert [story["id"] for story in res["related_stories"]] == ["US2"], (
        "line label [US2] relates US2"
    )


def test_task_pack_unknown_label_kept_in_stories(tmp_path: Path) -> None:
    root = build_project(tmp_path)
    res = pack(root, task="T002")
    assert res["task"]["stories"] == ["US1", "US9"], (
        "labels of stories missing from spec.md are kept"
    )
    assert [story["id"] for story in res["related_stories"]] == ["US1"], (
        "only real stories land in related_stories"
    )


def test_task_pack_without_labels_has_no_related_stories(tmp_path: Path) -> None:
    root = build_project(tmp_path)
    res = pack(root, task="T006")
    assert res["kind"] == "task", "T006 resolves"
    assert res["task"]["stories"] == [], "no [USn] label in the line"
    assert res["task"]["file"] == "docs/flows.md", "path from the task text"
    assert res["related_stories"] == [], "no labels means empty related stories"


# T009: идентификаторы, приоритет и форматы


@pytest.mark.parametrize(
    "kwargs, needle",
    [
        ({"story": "US9"}, "US9"),
        ({"requirement": "FR-009"}, "FR-009"),
        ({"criterion": "SC-009"}, "SC-009"),
        ({"task": "T999"}, "T999"),
    ],
)
def test_unknown_identifier_not_found(tmp_path: Path, kwargs: dict, needle: str) -> None:
    root = build_project(tmp_path)
    res = pack(root, **kwargs)
    assert res["error"] == "not_found", f"{needle}: must be not_found"
    assert needle in res["message"], f"{needle}: message names the identifier"


def test_unknown_requirement_does_not_substitute_neighbor(tmp_path: Path) -> None:
    root = build_project(tmp_path)
    res = pack(root, requirement="FR-009")
    flat = str(res)
    assert "FR-008" not in flat, "no neighbor requirement id"
    assert "Проект уже выбран" not in flat, "neighbor FR-001 text absent"
    assert "Пароль хранится безопасно" not in flat, "neighbor FR-002 text absent"


@pytest.mark.parametrize(
    "kwargs", [{"story": "X1"}, {"requirement": "FR"}, {"criterion": "SCX"}, {"task": "TT"}]
)
def test_bad_ref_format_is_invalid_ref(tmp_path: Path, kwargs: dict) -> None:
    root = build_project(tmp_path)
    res = pack(root, **kwargs)
    assert res["error"] == "invalid_ref", f"{kwargs}: bad format rejected"


def test_format_checked_only_for_selected_identifier(tmp_path: Path) -> None:
    root = build_project(tmp_path)
    res = pack(root, story="US1", requirement="XX")
    assert res["kind"] == "story", "story is the selected, narrower identifier"
    assert res["story"]["id"] == "US1", "US1 pack returned, not invalid_ref"


def test_refs_are_case_insensitive(tmp_path: Path) -> None:
    root = build_project(tmp_path)
    story_res = pack(root, story="us2")
    assert story_res["kind"] == "story" and story_res["story"]["id"] == "US2", (
        "lowercase story ref resolves US2"
    )
    task_res = pack(root, task="t003")
    assert task_res["kind"] == "task" and task_res["task"]["id"] == "T003", (
        "lowercase task ref resolves T003"
    )


def test_blank_refs_mean_outline(tmp_path: Path) -> None:
    root = build_project(tmp_path)
    res = pack_payload("001", "", "", "", "", root, "root")
    assert res["kind"] == "outline", "blank refs fall back to the outline"


def test_story_wins_over_requirement(tmp_path: Path) -> None:
    root = build_project(tmp_path)
    res = pack(root, story="US2", requirement="FR-002")
    assert res["kind"] == "story", "story is narrower than requirement"


def test_requirement_wins_over_criterion(tmp_path: Path) -> None:
    root = build_project(tmp_path)
    res = pack(root, requirement="FR-002", criterion="SC-001")
    assert res["kind"] == "requirement", "requirement precedes criterion"


def test_symlinked_spec_does_not_leak_outside_content(tmp_path: Path) -> None:
    root = build_project(tmp_path)
    outside = tmp_path.parent / f"outside-pack-{tmp_path.name}"
    outside.mkdir(exist_ok=True)
    (outside / "secret.md").write_text(
        "# outside\nleakword FR-777 US7 SC-777\n", encoding="utf-8"
    )
    spec = root / "specs" / "001-demo" / "spec.md"
    try:
        spec.symlink_to(outside / "secret.md")
    except OSError:
        pytest.skip("symlinks cannot be created on this filesystem")
    answers = [
        outline(root),
        pack(root, story="US1"),
        pack(root, requirement="FR-002"),
        pack(root, task="T003"),
    ]
    for res in answers:
        flat = str(res)
        assert "leakword" not in flat, "outside file content must not leak"
        assert "FR-777" not in flat and "US7" not in flat, "outside ids must not leak"


def test_pack_does_not_modify_tree(tmp_path: Path) -> None:
    root = build_project(tmp_path)
    before = tree_snapshot(root)
    outline(root)
    pack(root, story="US2", task="T003")
    pack(root, requirement="FR-002", criterion="SC-001")
    pack(root, feature="999")
    assert tree_snapshot(root) == before, "packing must not touch the file tree"


# GAP-12: время разбора тяжёлых строк


def _build_heavy_project(root: Path) -> Path:
    heavy = root / "specs" / "001-heavy"
    heavy.mkdir(parents=True)
    spec = [
        "# Feature Specification: Тяжёлый разбор",
        "",
        "## User Scenarios & Testing *(mandatory)*",
        "",
        "### User Story 1 - Заголовок (Priority: P1)",
        "",
        " " * 200_000,
        "",
        "**Why this priority**: Основа.",
        "",
        "---",
        "",
        "## Requirements *(mandatory)*",
        "",
        "- **FR-001**: Требование тяжёлой фичи.",
    ]
    long_run = "word.0-1/" * 22_222  # ~200k chars of [\w./-] without an extension
    tasks = [
        "# Tasks: Тяжёлый разбор",
        "",
        f"- [ ] T1 {long_run}",
        f"- [ ] T2 {'[US1]' * 20_000} text",
    ]
    write_docs(heavy, {"spec.md": spec, "tasks.md": tasks})
    return root.resolve()


def _timed(call: object) -> tuple[dict, float]:
    start = time.monotonic()
    result = call()  # type: ignore[operator]
    return result, time.monotonic() - start


def test_parse_time_heavy_documents(tmp_path: Path) -> None:
    """GAP-12: parsing finishes (and stays well under 2s) on 200k-char lines."""
    root = _build_heavy_project(tmp_path)
    outline_res, outline_time = _timed(lambda: outline(root, "001"))
    story_res, story_time = _timed(lambda: pack(root, story="US1"))
    task_res, task_time = _timed(lambda: pack(root, task="T1"))
    labels_res, labels_time = _timed(lambda: pack(root, task="T2"))
    assert outline_res["kind"] == "outline", "outline parses heavy documents"
    assert story_res["kind"] == "story", "story pack parses heavy documents"
    assert task_res["kind"] == "task", "task pack parses heavy documents"
    assert labels_res["kind"] == "task", "label-run task parses heavy documents"
    assert outline_time < 2.0, f"outline took {outline_time:.3f}s"
    assert story_time < 2.0, f"story pack took {story_time:.3f}s"
    assert task_time < 2.0, f"task pack took {task_time:.3f}s"
    assert labels_time < 2.0, f"label-run task pack took {labels_time:.3f}s"


# GAP-13: предел цифр в идентификаторах


def test_more_than_nine_digits_is_invalid_ref(tmp_path: Path) -> None:
    root = build_project(tmp_path)
    for kwargs in (
        {"story": "US" + "1" * 4301},
        {"requirement": "FR-" + "1" * 4301},
        {"task": "T" + "9" * 4301},
    ):
        res = pack(root, **kwargs)
        assert res["error"] == "invalid_ref", f"{kwargs}: over-limit digits rejected"
        assert set(res) == {"error", "message"}, f"{kwargs}: no content on failure"


def test_overlong_numbers_in_documents_are_ignored(tmp_path: Path) -> None:
    root = build_project(tmp_path)
    huge_story = root / "specs" / "001-huge"
    huge_story.mkdir(parents=True)
    big_number = "1" * 4301
    spec = [
        "# Feature Specification: Огромные номера",
        "",
        "## User Scenarios & Testing *(mandatory)*",
        "",
        f"### User Story {big_number} - Огромная история (Priority: P1)",
        "",
        "### User Story 2 - Обычная история (Priority: P2)",
        "",
        "## Requirements *(mandatory)*",
        "",
        "- **FR-001**: Обычное требование.",
    ]
    tasks = [
        "# Tasks: Огромные номера",
        "",
        f"- [ ] T1 [US{big_number}] Cleanup",
    ]
    write_docs(huge_story, {"spec.md": spec, "tasks.md": tasks})
    res = outline(root, "001-huge")
    assert all(
        story["id"] != f"US{big_number}" for story in res["stories"]
    ), "overlong story number is not parsed"
    assert [story["id"] for story in res["stories"]] == ["US2"], (
        "only the normal story reaches the outline"
    )
    task_res = pack(root, feature="001-huge", task="T1")
    assert task_res["kind"] == "task", "T1 with a huge label still resolves"
    assert task_res["task"]["stories"] == [], "huge label is not kept in stories"
    assert task_res["related_stories"] == [], "no story body behind a huge label"


# GAP-14: лимит related_stories


def _build_related_project(root: Path, count: int, number: str) -> Path:
    feature = root / "specs" / number
    feature.mkdir(parents=True)
    spec = [
        "# Feature Specification: Много связей",
        "",
        "## User Scenarios & Testing *(mandatory)*",
        "",
    ]
    for index in range(1, count + 1):
        spec += [
            f"### User Story {index} - История {index} (Priority: P1)",
            "",
            f"Текст истории {index} упоминает FR-001.",
            "",
            "**Why this priority**: важна.",
            "",
            "**Independent Test**: проверка SC-001.",
            "",
            "---",
            "",
        ]
    spec += [
        "## Requirements *(mandatory)*",
        "",
        "- **FR-001**: Общее требование.",
        "",
        "## Success Criteria *(mandatory)*",
        "",
        "- **SC-001**: Общий критерий.",
    ]
    labels = " ".join(f"[US{index}]" for index in range(1, count + 1))
    tasks = ["# Tasks: Много связей", "", f"- [ ] T1 {labels} Work"]
    write_docs(feature, {"spec.md": spec, "tasks.md": tasks})
    return root.resolve()


def test_related_stories_capped_at_twenty_for_requirement(tmp_path: Path) -> None:
    root = _build_related_project(tmp_path, 25, "011-req-cap")
    res = pack(root, feature="011-req-cap", requirement="FR-001")
    assert res["kind"] == "requirement", "requirement pack resolves"
    related = res["related_stories"]
    assert len(related) == _RELATED_LIMIT == 20, "at most 20 related stories"
    assert res["truncated"] is True, "25 candidates truncate the answer"
    assert [story["id"] for story in related] == [
        f"US{i}" for i in range(1, 21)
    ], "stories kept in number order, lowest first"
    assert set(res) == {
        "project",
        "feature",
        "kind",
        "item",
        "related_stories",
        "truncated",
    }, "truncated is a first-class key of the pack"


def test_related_stories_capped_at_twenty_for_criterion(tmp_path: Path) -> None:
    root = _build_related_project(tmp_path, 25, "012-crit-cap")
    res = pack(root, feature="012-crit-cap", criterion="SC-001")
    assert res["kind"] == "success_criterion", "criterion pack resolves"
    assert len(res["related_stories"]) == 20, "at most 20 related stories"
    assert res["truncated"] is True, "25 candidates truncate the answer"
    assert [story["id"] for story in res["related_stories"]] == [
        f"US{i}" for i in range(1, 21)
    ], "stories kept in number order"


def test_related_stories_capped_at_twenty_for_task(tmp_path: Path) -> None:
    root = _build_related_project(tmp_path, 25, "013-task-cap")
    res = pack(root, feature="013-task-cap", task="T1")
    assert res["kind"] == "task", "task pack resolves"
    assert res["task"]["stories"] == [f"US{i}" for i in range(1, 26)], (
        "all 25 labels of the line are listed"
    )
    assert len(res["related_stories"]) == 20, "at most 20 related stories"
    assert res["truncated"] is True, "25 candidates truncate the answer"
    assert [story["id"] for story in res["related_stories"]] == [
        f"US{i}" for i in range(1, 21)
    ], "stories kept in number order"


def test_related_stories_not_truncated_under_limit(tmp_path: Path) -> None:
    root = _build_related_project(tmp_path, 3, "014-under-cap")
    for kwargs in ({"requirement": "FR-001"}, {"criterion": "SC-001"}, {"task": "T1"}):
        res = pack(root, feature="014-under-cap", **kwargs)
        assert len(res["related_stories"]) == 3, f"{kwargs}: all stories related"
        assert res["truncated"] is False, f"{kwargs}: under the limit is not truncated"


def test_story_pack_has_no_truncated_key(tmp_path: Path) -> None:
    root = _build_related_project(tmp_path, 25, "015-story-no-cap")
    res = pack(root, feature="015-story-no-cap", story="US1")
    assert res["kind"] == "story", "story pack resolves"
    assert "truncated" not in res and "truncated" not in res["story"], (
        "story pack carries no truncated field"
    )
