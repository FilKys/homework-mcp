# Tasks: Пакет одной истории

**Input**: Design documents from `/specs/003-story-pack/`

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/mcp.md, quickstart.md

**Tests**: включены — проект проверяется `pytest` (см. plan.md, AGENTS.md «проверки зелёные»).

## Format: `[ID] [P?] [Story] Description`

- **[P]**: разные файлы, нет зависимости от незакрытых задач
- **[Story]**: US1 — оглавление фичи, US2 — один рабочий кусок

## Phase 1: Foundational

**Purpose**: разбор документов фичи в `pack.py` — блокирует обе истории

- [x] T001 Implement чтение фичи в `src/specserver/pack.py`: каталог по номеру или «номер-имя» через `_feature_dirs` из `search.py`; читаются только `spec.md`, `plan.md`, `tasks.md` через `_openable` (обычный файл внутри проекта, не больше 2 МиБ; symlink наружу пропускается); `feature` проверяется видом «номер» / «номер-имя»; ни одного каталога или неверный вид → `{"error": "not_found", "message": "фича не найдена: <feature>"}`, несколько каталогов с одним номером → `{"error": "ambiguous_feature", "features": [...]}` (FR-001, FR-008)
- [x] T002 Implement разбор историй в `src/specserver/pack.py`: заголовок `### User Story <число> - <заголовок> (Priority: <P>)` внутри раздела User Scenarios; `why` (`**Why this priority**:`), `independent_test` (`**Independent Test**:`), сценарии — нумерованные строки после `**Acceptance Scenarios**:` с разбором `**Given**`, `**When**`, `**Then**` (недостающая часть — `""`, при повторе маркера часть идёт до следующего маркера); граничные случаи — элементы списка раздела «Edge Cases» с заголовком `##` или `###`; заголовок `####` внутри истории её не закрывает, заголовок без `(Priority: …)` даёт `priority: ""`; описание истории — абзацы до `**Why this priority**` — в поле `description` (FR-004, SC-002)
- [x] T003 Implement разбор требований, критериев и задач в `src/specserver/pack.py`: `- **FR-<число>**:` и `- **SC-<число>**:` с текстом после двоеточия; строки `tasks.md` вида `- [x| ] T<число> [P] [US<n>] текст` → `{id, done, parallel, file, stories, text}`, где `file` — первый путь файла в тексте (с расширением) или `""`, `stories` — все `[US<n>]` строки (FR-005, FR-006)
- [x] T004 Implement оглавление в `src/specserver/pack.py`: `kind=outline`, истории `{id, title, priority}`, требования и критерии `{id, text}`, `open_tasks` — число строк `[ ]` в `tasks.md`, `open_questions` — строки с `[NEEDS CLARIFICATION` (обе формы маркера) в `spec.md`, `plan.md`, `tasks.md` с `{path, line, text}`, путь относительно проекта; предел 20, при обрезке `truncated=true`; `tasks.md` или `plan.md` отсутствует — как пустой (FR-002, SC-001)
- [x] T005 Implement пакет истории в `src/specserver/pack.py`: `kind=story`, тело истории: `id`, `title`, `priority`, `description`, `why`, `independent_test`, сценарии, граничные случаи (ярлык `US<n>` или непустой заголовок истории в строке; строка без привязки — общая, входит в каждый пакет), `requirements` и `success_criteria` — номера `FR-`/`SC-` из текста истории (заголовок, описание, проверка, сценарии, её граничные случаи, текст её задач), в порядке номера; номер без текста — в `missing_refs`; `tasks` — строки с ярлыком истории, без задач — `[]`; истории нет → `not_found` (FR-004, FR-005, FR-006, FR-008, SC-002)
- [x] T006 Implement пакеты требования, критерия и задачи в `src/specserver/pack.py`: `kind=requirement` (`item{id, text}`), `kind=success_criterion` (`item{id, text}`), `kind=task` (`task` — строка задачи); `related_stories` — полные пакеты историй, чей номер встречается в тексте пункта (для задачи — ярлыки `[US<n>]` строки плюс ярлык из `story`, если задан), в порядке номера, без обёртки `project`/`feature`/`kind`; идентификатор без текста → `{"error": "not_found", "message": "не найдено: <идентификатор>"}` (FR-005, FR-007, FR-008, SC-003)
- [x] T007 Implement разбор аргументов и сборку ответа в `src/specserver/pack.py`: точка входа `pack_payload(feature, story, requirement, criterion, task, project_path, project_name)`; формат идентификаторов `US<число>`, `FR-<число>`, `SC-<число>`, `T<число>` без учёта регистра, иначе у выбранного идентификатора `{"error": "invalid_ref", "message": "…"}`; приоритет `task` > `story` > `requirement` > `criterion` > оглавление, остальные аргументы не проверяются; успех — `{project, feature, kind, …}` по `contracts/mcp.md`; пустая строка аргумента считается незаданной; модуль не пишет файлы (FR-001, FR-002, FR-003, FR-008, SC-004)

**Checkpoint**: `pack.py` собирается, ruff чистый

## Phase 2: User Story 1 — Оглавление фичи (P1) 🎯 MVP

**Goal**: один запрос без идентификатора называет границы фичи

**Independent Test**: две истории и три требования → обе истории, три требования и число открытых задач, без сценариев

- [x] T008 [US1] Unit test в `tests/unit/test_pack.py`: фича с двумя историями, тремя требованиями, двумя критериями, открытым вопросом в `spec.md` и в `tasks.md`; оглавление по номеру и по «номер-имя» возвращает обе истории с приоритетом, три требования, два критерия, `open_tasks`, `open_questions` и не содержит сценариев; неизвестная фича → `not_found`; без `tasks.md` — `open_tasks: 0` (FR-001, FR-002, SC-001)
- [x] T010 [US1] Register tool `story_pack` в `src/specserver/server.py`: аргументы `feature`, `story`, `requirement`, `criterion`, `task`, `project`; проект разрешается через `resolve_project` среза 001 с ответами `ambiguous` / `outside_root` / `not_a_project` как у `projects`; файловая работа — через `anyio.to_thread.run_sync` (FR-001)

**Checkpoint**: оглавление возвращается одним запросом через `/mcp`

## Phase 3: User Story 2 — Один рабочий кусок (P1)

**Goal**: история или задача приходит со сценариями и строками задач

**Independent Test**: история — приоритет, проверка, сценарии и свои задачи; задача — своя строка и её история

- [x] T009 [US2] Unit test в `tests/unit/test_pack.py`: пакет истории несёт приоритет, `independent_test`, свои сценарии «дано / когда / тогда», граничные случаи и ноль сценариев другой истории; строки задач — `id`, `done`, `parallel`, `file` (`""` без пути), `stories`; требование из текста истории — в `requirements`, номер без текста — в `missing_refs`; история без задач — `tasks: []`; пакет задачи — ровно одна строка и `related_stories` с историей её ярлыка; неизвестные история, `FR-`, `SC-`, `T-` → `not_found`; неверный формат → `invalid_ref`; задача и история разных историй — пакет задачи только по ярлыкам строки, `story` не влияет; требования из текста задачи — в пакете задачи; `### Edge Cases`; `feature="../src"` → `not_found`; игнорируемый аргумент с неверным форматом не мешает; нет `related_stories` → `[]`; symlink наружу не читается (FR-003–FR-008, SC-002, SC-003, edge cases)

**Checkpoint**: один запрос даёт кусок, достаточный для теста и кода

## Phase 4: Интеграция и документация

**Purpose**: инструмент доступен по `/mcp` и описан

- [x] T011 [US2] Integration test в `tests/integration/test_story_pack.py`: через реальное приложение `/mcp` — оглавление по фиче проекта tmp-каталога, пакет истории, пакет задачи, `not_found` по неизвестному идентификатору, отказы проекта как у `projects`, список инструментов содержит `story_pack` (SC-004)
- [x] T012 Обновить `README.md`: строка об аргументах `story_pack` и ответах-отказах
- [x] T013 Финальная проверка: `.venv/bin/pytest` и `.venv/bin/ruff check .` зелёные, ошибок `F401`/`F841` нет
