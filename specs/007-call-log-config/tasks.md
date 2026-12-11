# Tasks: Журнал вызова и примеры подключения

**Input**: Design documents from `/specs/007-call-log-config/`

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/call-log.md, contracts/examples.md, quickstart.md

**Tests**: включены — pytest (plan.md). Пишет ZCode вместе с кодом этой спеки. Ответы инструментов не менять.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: разные файлы, нет зависимости от незакрытых задач
- **[Story]**: US1 — строка вызова, US2 — пример IDE, US3 — пример окружения

## Phase 1: Setup

**Purpose**: чистые функции строки, без новых пакетов

- [ ] T001 Create `src/specserver/calllog.py`: `redact` и `format_call` по `data-model.md` и `contracts/call-log.md`. `content` → `{"omitted": N}` (N = `len` строки, иначе `len(str)`). Секретный ключ (без учёта регистра содержит `password`, `secret`, `token`, `authorization`, `api_key`, `apikey`, `credential` или `private_key`) → `"***"`. `content` проверяется раньше секретных имён. Прочие значения как есть, вложенные объекты и списки тоже. Строка: `specserver tool=<имя> status=<success|error> args=<json>` с `ensure_ascii=False`. Пакеты в `pyproject.toml` не добавлять.

## Phase 2: Foundational

**Purpose**: обёртка вызова — блокирует US1

- [ ] T002 Add `logged_tool` в `src/specserver/calllog.py`: `functools.wraps`; после возврата или исключения одна строка через `print(..., flush=True)`. `error`, если исключение или возврат — `dict` с ключом верхнего уровня `error`; иначе `success` (в том числе `ambiguous` и `run_allowed` со `status` `ok`/`failed`/`timeout`/`busy`/`rejected`). Исключение после строки пробросить. Тело ответа в строку не входит (`contracts/call-log.md`).

**Checkpoint**: маскирование и строка проверяются без MCP

## Phase 3: User Story 1 - Видеть, чем кончился вызов (Priority: P1) 🎯 MVP

**Goal**: каждый из семи инструментов пишет одну строку, клиент получает прежний JSON

**Independent Test**: `projects` → строка `status=success`; `project_init` со слотом `../escape` → `status=error` и прежний отказ

### Tests for User Story 1

- [ ] T003 [P] [US1] Unit test в `tests/unit/test_calllog.py`: `content` длиной 24 → `{"omitted": 24}` и текста нет (SC-003); ключ `token` → `***`; `query` не меняется; `format_call` для `spec_search` совпадает с примером в `contracts/call-log.md`; словарь `{"error": "not_found"}` → `error`; `{"status": "failed"}` и `{"ambiguous": true}` → `success`; исключение даёт `error` и пробрасывается (FR-005, FR-006, FR-007, FR-009)

### Implementation for User Story 1

- [ ] T004 [US1] Обернуть в `src/specserver/server.py` все семь инструментов декоратором `logged_tool` непосредственно над `def`, под `@mcp.tool()`: `projects`, `spec_search`, `story_pack`, `next_tasks`, `run_allowed`, `project_init`, `spec_import`. Сигнатуры не менять. Словари ответов не менять (FR-001–FR-004, FR-008)
- [ ] T005 [US1] Integration test в `tests/integration/test_call_log.py` по образцу клиента в `tests/integration/test_store_tools.py`: `tools/call` `projects` — в stdout ровно одна строка `specserver tool=projects status=success`; `project_init` с `slot` `../escape` — `status=error` и тело ответа по-прежнему `invalid_slot`; `GET /health` строку `specserver tool=` не пишет (SC-001, SC-002, FR-010)
- [ ] T006 [US1] В `README.md`, раздел «Запуск и проверка», одно предложение: вызов инструмента печатает строку `specserver tool=… status=success|error` с обезличенными аргументами (FR-001)

**Checkpoint**: по логу контейнера видно имя инструмента и исход

## Phase 4: User Story 2 - Пример подключения IDE (Priority: P2)

**Goal**: в корне лежит `mcp.json`, руководство говорит, куда его скопировать

**Independent Test**: `mcp.json` совпадает с блоком README; названы `~/.cursor/mcp.json` и `.cursor/mcp.json` проекта агента

- [ ] T007 [P] [US2] Create `mcp.json` в корне репозитория — JSON из `contracts/examples.md` (FR-011, FR-013)
- [ ] T008 [US2] Update `README.md`, раздел «Подключение к агенту»: блок JSON тот же, что в `mcp.json`; фраза, что образец — файл `mcp.json` в корне; места копии остаются `~/.cursor/mcp.json` и `.cursor/mcp.json` проекта агента; фраза про ZCode и тот же URL остаётся (FR-012, SC-004)

**Checkpoint**: файл в корне IDE сам не подключает

## Phase 5: User Story 3 - Пример окружения (Priority: P2)

**Goal**: `.env.example` и compose с прежними умолчаниями

**Independent Test**: в примере `WORK_ROOT=/work` и `SPECKIT_SKELETON=/opt/speckit-skeleton`; без своего `.env` `/health` → `{"status":"ok"}`

- [ ] T009 [P] [US3] Create `.env.example` в корне по `contracts/examples.md`, включая комментарий, что пути внутри контейнера и том остаётся `./work` → `/work` (FR-014)
- [ ] T010 [P] [US3] Update `docker-compose.yml`: `WORK_ROOT: ${WORK_ROOT:-/work}`, `SPECKIT_SKELETON: ${SPECKIT_SKELETON:-/opt/speckit-skeleton}`. `ports` и `volumes` не менять (FR-015)
- [ ] T011 [US3] Update `README.md` пункт про `WORK_ROOT` и `SPECKIT_SKELETON`: отсылка к `.env.example`; без своего `.env` значения те же (FR-016, SC-005)

**Checkpoint**: отсутствующий `.env` ничего не меняет

## Phase 6: Polish

- [ ] T012 [P] Update `ARCHITECTURE.md`: одно предложение — каждый вызов инструмента печатает имя, обезличенные аргументы и `success` или `error`
- [ ] T013 Run `.venv/bin/pytest` и `.venv/bin/ruff check .` — зелёные; сценарии `quickstart.md` сходятся со строкой и двумя файлами

## Dependencies & Execution Order

- Phase 1 → Phase 2 → US1 → US2 → US3 → Polish
- T003 параллелен T004 (разные файлы, оба после T002). T005 после T004
- T007 параллелен T009 и T010
- T006, T008 и T011 — один `README.md`, строго по порядку
- US2 и US3 код сервера не ждут, кроме общего README после T006

## Parallel Example: User Story 1

```bash
# После T002, разные файлы:
Task: "Unit test в tests/unit/test_calllog.py"
Task: "Обернуть семь инструментов в src/specserver/server.py"
```

## Implementation Strategy

MVP — Phase 1–3 (T001–T006): строка в выводе и прежние ответы.

Дальше T007–T008 (файл IDE), затем T009–T011 (пример окружения), затем T012–T013.

Код этой спеки пишет ZCode. Ветку не создавать: каталог `specs/007-call-log-config` на `main`.
