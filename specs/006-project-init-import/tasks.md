# Tasks: Инициализация проекта и перенос спецификаций

**Input**: Design documents from `/specs/006-project-init-import/`

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/mcp.md, quickstart.md

**Tests**: включены — pytest (plan.md, AGENTS.md).

## Format: `[ID] [P?] [Story] Description`

- **[P]**: разные файлы, нет зависимости от незакрытых задач
- **[Story]**: US1 — init пустого слота, US2 — перенос файлов, US3 — чтение с диска без переноса

## Phase 1: Setup

**Purpose**: каркас Spec Kit в образе

- [x] T001 Create `skeleton/.specify/` копией `.specify/` этого репозитория без `feature.json` и без git-расширения; пустой `skeleton/specs/`; `init-options.json` как сейчас (`integration` zcode, без extension git)
- [x] T002 [P] Update `Dockerfile`: `COPY skeleton /opt/speckit-skeleton`, переменная `SPECKIT_SKELETON=/opt/speckit-skeleton` (в тестах путь задаётся аргументом функции)

## Phase 2: Foundational

**Purpose**: запись слота в `store.py` — блокирует все истории

- [x] T003 Implement имя слота и корень в `src/specserver/store.py`: `name` — один сегмент `^[A-Za-z0-9._][A-Za-z0-9._-]*$`, не `.` и не `..`; путь `root.resolve() / name` остаётся внутри `root.resolve()`; иначе исходы `INVALID_SLOT` / `OUTSIDE_ROOT` (data-model, FR-001, FR-006)
- [x] T004 Implement `init_slot(root, name, skeleton)` в `src/specserver/store.py`: если `(slot/specs).is_dir()` или `(slot/.specify).is_dir()` — `ALREADY_INITIALIZED` без записи; иначе копия skeleton (`shutil.copytree`) в слот, успех `CREATED` с `written=[".specify/", "specs/"]` (FR-002, FR-003, FR-010, FR-012)
- [x] T005 Implement валидацию набора в `src/specserver/store.py`: `posixpath.normpath`; путь начинается с `specs/` или `.specify/`; нет `..`, NUL, абсолютного; UTF-8; размер ≤ 2097152 байт; дубликаты `path` — `duplicate_path`; пустой список — `EMPTY_FILES` (FR-004, FR-005, FR-006)
- [x] T006 Implement `import_files(root, name, files, skeleton)` в `src/specserver/store.py`: нет каркаса — сначала `init_slot`; staging-копия текущих `specs/` и `.specify/` + наложение `files`; успех — `os.replace` обоих каталогов; любая ошибка до replace — удалить staging, диск как был (`WRITE_FAILED`); файлы не из набора сохраняются (FR-007, FR-008)

**Checkpoint**: запись на диске проверяема без MCP

## Phase 3: User Story 1 - Завести проект без спек (Priority: P1) 🎯 MVP

**Goal**: `project_init` создаёт слот, `projects` его видит, повтор — отказ

**Independent Test**: init `demo` на пустом корне → `projects` с `project=demo` даёт `selected`; второй init — `already_initialized`

- [x] T007 [US1] Unit test в `tests/unit/test_store.py`: init на tmp-root; слот содержит `.specify/` и пустой `specs/`; нет исходников приложения; повторный init — `ALREADY_INITIALIZED` и дерево не меняется; `invalid_slot` для `/abs`, `a/b`, `..`, пустой строки (FR-002, FR-003, SC-001)
- [x] T008 [US1] Register tool `project_init` в `src/specserver/server.py`: аргумент `slot`; замок `asyncio.Lock` на канонический путь слота; занятый замок — сразу `{"error":"busy"}` без ожидания; вызов `init_slot` через `anyio.to_thread.run_sync`; скелетон из `SPECKIT_SKELETON` или `/opt/speckit-skeleton`; ответы по `contracts/mcp.md` (FR-001, FR-009, FR-010)
- [x] T009 [US1] Integration test в `tests/integration/test_store_tools.py`: `/mcp` `project_init` → `projects` выбирает слот; повтор — `already_initialized`; `invalid_slot`; два параллельных init одного слота — один успех, другой `busy` (SC-001, SC-005)

**Checkpoint**: пустой том после init перестаёт быть «нет проектов»

## Phase 4: User Story 2 - Перенести существующие спеки (Priority: P1)

**Goal**: `spec_import` кладёт набор файлов; плохой путь не меняет слот

**Independent Test**: import `specs/001-demo/spec.md` → `spec_search` `001` с `project=demo` находит файл; набор с `src/a.py` — `invalid_path`, первого файла нет

- [x] T010 [US2] Unit test в `tests/unit/test_store.py`: import двух допустимых файлов — оба на диске (SC-002); второй import одного нового файла не удаляет старые (FR-007); `../x`, `src/a.py`, абсолютный, дубликат, пустой набор, файл > 2 МиБ — отказ и дерево как до вызова (FR-005, FR-008, SC-003)
- [x] T011 [US2] Register tool `spec_import` в `src/specserver/server.py`: аргументы `slot` и `files` (`path`, `content`); тот же замок слота, что у init; `import_files` в thread; ответы по `contracts/mcp.md`; `initialized: true` только если каркас создан в этом вызове (FR-004, FR-009)
- [x] T012 [US2] Integration test в `tests/integration/test_store_tools.py`: import через `/mcp` + `spec_search` query `001`; отказ `invalid_path` не оставляет файлов набора; `empty_files`; `busy` при параллельном import того же слота (SC-002, SC-003, SC-005)

**Checkpoint**: спеки из сессии лежат в слоте и ищутся

## Phase 5: User Story 3 - Новая спека на том же диске (Priority: P2)

**Goal**: файл, появившийся в слоте без import, виден поиску

**Independent Test**: после init записать `specs/002-pay/spec.md` напрямую в tmp-слот; `spec_search` `002` находит фичу без `spec_import`

- [x] T013 [US3] Integration test в `tests/integration/test_store_tools.py`: init слота; ручная запись `specs/002-pay/spec.md` в каталог слота; `spec_search` с `query=002` и `project=<slot>` возвращает попадание; `spec_import` не вызывался (FR-011, SC-004)

**Checkpoint**: совпадение тома с IDE не требует повторного переноса

## Phase 6: Polish

- [x] T014 [P] Update `README.md`: как вызвать `project_init` / `spec_import`, что слот — имя под `/work`, что при томе на git-корень IDE import для новых файлов не нужен
- [x] T015 [P] Update `AGENTS.md` и `ARCHITECTURE.md`: сервер может писать только `specs/` и `.specify/` слота под `WORK_ROOT` через `project_init` и `spec_import`; git-ветки не создаёт
- [x] T016 Run `.venv/bin/pytest` и `.venv/bin/ruff check .` — зелёные; `F401`/`F841` нет

## Dependencies & Execution Order

- Phase 1 → Phase 2 → US1 → US2 → US3 → Polish
- T002 параллелен T001; T014 и T015 параллельны
- T004 зависит от T003; T006 от T004 и T005
- T008 после T004 и T007; T011 после T006 и T008 (общий замок)

## Implementation Strategy

MVP = Phase 1–3 (`project_init`). Затем import. US3 — только тест на существующий поиск.
