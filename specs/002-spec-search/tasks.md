# Tasks: Поиск по спецификациям

**Input**: Design documents from `/specs/002-spec-search/`

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/mcp.md, quickstart.md

**Tests**: включены — проект проверяется `pytest` (см. plan.md, AGENTS.md «проверки зелёные»).

## Format: `[ID] [P?] [Story] Description`

- **[P]**: разные файлы, нет зависимости от незакрытых задач
- **[Story]**: US1 — найти фичу по номеру, US2 — найти по словам, US3 — сузить вид документа

## Phase 1: Foundational

**Purpose**: модуль поиска без транспорта — блокирует все истории

- [x] T001 Implement `src/specserver/search.py`: карта видов документов (`spec` → `spec.md`, `plan` → `plan.md`, `tasks` → `tasks.md`, `contract` → `contracts/**`, `checklist` → `checklists/**`, `constitution` → `.specify/memory/constitution.md` с `feature=""`, `open_questions` → фильтр маркера `[NEEDS CLARIFICATION]` в `spec.md`), перебор каталогов `specs/<номер-имя>`, чтение только обычных файлов `.md` с реальным путём внутри проекта (symlink наружу пропускается), путь в попадании — относительно проекта с `/` (FR-003, FR-004, FR-006)
- [x] T002 Implement разбор строки в `src/specserver/search.py`: пустая строка → `empty_query`; первый элемент вида `\d{1,6}` или `\d{1,6}-[\w-]+`, у которого есть каталог в `specs/`, задаёт фичу, остаток — слова; номер без каталога → пустой список; номер без слов → по одному попаданию на документ фичи (строка 1) (FR-001, FR-002, FR-008, edge cases)
- [x] T003 Implement проход по словам в `src/specserver/search.py`: построчно, без учёта регистра, все слова — подстроки строки; попадание несёт `feature`, `path`, `heading` (ближайшая строка `#`…`######` выше или `""`), `line` (с 1), `fragment` (строка не длиннее 300 символов), `kind`, `open_question`; одна строка — одно попадание; порядок — вид документа, путь, номер строки; предел `limit=20`, при обрезке `truncated=true` (FR-003, FR-006, FR-007, SC-004)
- [x] T004 Implement сужение вида в `src/specserver/search.py`: `kind` из списка ограничивает документы; `open_questions` оставляет только строки с маркером и позволяет опустить строку поиска (GAP-1); неизвестный вид → `unknown_kind` со списком видов; без вида — все виды, включая конституцию (FR-004, FR-005, US3, edge cases)
- [x] T005 Implement сборку ответа в `src/specserver/search.py`: успех `{project, query, kind, hits, limit, truncated}`; пустой результат — `hits: []`; отказы `empty_query`, `unknown_kind` в формате `contracts/mcp.md`; модуль не пишет файлы (FR-007, FR-008)

**Checkpoint**: `search.py` собирается, ruff чистый

## Phase 2: User Story 1 — Найти фичу по номеру (P1) 🎯 MVP

**Goal**: номер фичи или имя каталога ограничивает поиск каталогом фичи

**Independent Test**: две фичи в проекте — по номеру первой попадания только из неё

- [x] T006 [US1] Unit test в `tests/unit/test_search.py`: две фичи `001-login`, `002-pay`; поиск `001` и `001-login` даёт попадания только из `specs/001-login/`; `999` → `hits: []`; номер вместе со словами ищет слова внутри каталога (FR-002, FR-008, SC-001)
- [x] T010 [US1] Register tool `spec_search` в `src/specserver/server.py`: аргументы `query`, `kind`, `project`; проект разрешается через `resolve_project` среза 001 и ответами `ambiguous` / `outside_root` / `not_a_project` как у `projects`; порядок отказов по `contracts/mcp.md` (FR-001)

**Checkpoint**: инструмент отвечает по номеру фичи через `/mcp`

## Phase 3: User Story 2 — Найти по словам (P1)

**Goal**: слово из требования находится с путём, разделом, строкой и коротким фрагментом

**Independent Test**: слово есть в одном требовании — одно попадание с заголовком раздела

- [x] T007 [US2] Unit test в `tests/unit/test_search.py`: слово в одном требовании → попадание с `feature`, `path`, `heading`, `line`, `fragment` короче файла; отсутствующее слово → `hits: []`; часто встречающееся слово → не больше 20 попаданий, `truncated=true`, ни один `fragment` не равен файлу целиком (FR-003, FR-006, FR-007, SC-002, SC-004)

**Checkpoint**: поиск по словам возвращает места, а не файлы

## Phase 4: User Story 3 — Сузить вид документа (P2)

**Goal**: фильтр вида оставляет только нужные документы или только открытые вопросы

**Independent Test**: маркер открытого вопроса и обычное требование — фильтр открытых вопросов возвращает только маркер

- [x] T008 [US3] Unit test в `tests/unit/test_search.py`: `kind=open_questions` без строки → только строки с `[NEEDS CLARIFICATION]`, `open_question=true`, 0 строк без маркера; `kind=tasks` → только `tasks.md`; без вида → попадания из всех видов, включая конституцию с `feature=""` (FR-004, FR-005, SC-003)
- [x] T009 [US3] Unit test в `tests/unit/test_search.py` на edge cases: пустая строка → `empty_query` без списка файлов; строка с маркером попадает под `spec` и `open_questions` — в ответе одна; `kind=nope` → `unknown_kind`; поиск не меняет дерево файлов (FR-001, FR-007)
- [x] T011 [US1] Integration test в `tests/integration/test_spec_search.py`: `tools/call` имени `spec_search` через реальное ASGI-приложение (httpx) — по номеру, по словам, `kind=open_questions` без строки, пустая строка → `empty_query` (FR-001, FR-005)

**Checkpoint**: вид документа сужает ответ, открытые вопросы запрашиваются отдельно

## Phase 5: Polish

- [x] T012 [P] Update `README.md`: аргументы `spec_search` (`query`, `kind`, `project`), виды документов, предел 20, пример по `specs/002-spec-search/quickstart.md`
- [x] T013 Run `pytest` и `ruff check` — оба зелёные; убедиться, что `specs/` и `.specify/` целевого проекта не изменялись поиском

## Dependencies & Execution Order

- Phase 1 → Phase 2 (T010 после T005) → Phase 3 → Phase 4 → Phase 5
- T006–T009 после T001–T005; T011 после T010; T013 в конце

## Implementation Strategy

MVP = Phase 1 + T006 + T010 (модуль поиска и инструмент по номеру). Затем слова (US2) и виды документов (US3). Документация и полный прогон — в конце.
