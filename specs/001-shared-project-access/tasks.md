# Tasks: Общий доступ к проектам со спецификациями

**Input**: Design documents from `/specs/001-shared-project-access/`

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/mcp.md, quickstart.md

**Tests**: включены — проект проверяется `pytest` (см. plan.md, AGENTS.md «проверки зелёные»).

## Format: `[ID] [P?] [Story] Description`

- **[P]**: разные файлы, нет зависимости от незакрытых задач
- **[Story]**: US1 — несколько сессий, US2 — выбрать проект, US3 — не угадывать проект

## Phase 1: Setup

**Purpose**: каркас проекта и контейнер

- [x] T001 Create `pyproject.toml` (Python 3.12, deps: `mcp`, `uvicorn`, `starlette`, `httpx` — для тестов; dev: `pytest`, `ruff`) и пакет `src/specserver/` (`__init__.py`, `__main__.py`)
- [x] T002 [P] Create `Dockerfile` на `python:3.12-slim` (без Node) и `docker-compose.yml`: том в `/work`, порт `127.0.0.1:8080`, запуск `python -m specserver`

## Phase 2: Foundational

**Purpose**: логика пути и живость — блокируют все истории

- [x] T003 Implement `src/specserver/paths.py` (полная логика, включая US3): корень из `WORK_ROOT` (по умолчанию `/work`); `resolve_project(name)` по контракту `contracts/mcp.md` — абсолютное имя и `..` → `outside_root`; `(root/name).resolve()` вне корня (включая symlink) → `outside_root`; нет `specs/` и `.specify/` → `not_a_project`; корень — проект без имени → корень; ≥2 кандидата без имени → список (`ambiguous`); 0 → `no_projects`; только чтение каталогов
- [x] T004 [P] Implement `src/specserver/health.py` + маршрут `GET /health`: ответ `{"status":"ok"}`, без чтения каталогов и без поиска (FR-008)

**Checkpoint**: пути и живость готовы, истории можно делать

## Phase 3: User Story 1 — Несколько сессий сразу (P1) 🎯 MVP

**Goal**: один сервер обслуживает несколько сессий, ответы не перемешиваются

**Independent Test**: два одновременных обращения к `/mcp` с разными `Mcp-Session-Id` — каждый получает свой ответ

- [x] T005 [US1] Implement `src/specserver/server.py`: FastMCP (Streamable HTTP), ASGI-приложение с `/mcp` и `/health`, заголовок `Mcp-Session-Id` ведёт состояние сессии средствами транспорта
- [x] T006 [US1] Implement tool `projects` (реестр инструмента, тела пока не требует): вызов возвращает `{"status":"ok"}` сессии-заголовку, без обращений к каталогам
- [x] T007 [US1] Integration test в `tests/integration/test_sessions.py`: два одновременных клиента `/mcp` (httpx), разные `Mcp-Session-Id`, ответы не перемешаны (US1 acceptance 1–2)

**Checkpoint**: сервер поднимается, две сессии получают раздельные ответы

## Phase 4: User Story 2 — Выбрать проект (P1)

**Goal**: агент называет относительный путь проекта — запрос читает только его; корень-проект читается без имени

**Independent Test**: корень-проект без имени читает корень; несколько проектов с именем — только названный

- [x] T008 [US2] Wire tool `projects` в `server.py` на `resolve_project`: валидное имя → `{"selected": имя, "projects": [имя]}`; корень-проект без имени → выбран корень (FR-004, FR-006)
- [x] T009 [US2] Unit test в `tests/unit/test_paths.py`: корень-проект без имени; валидный относительный путь внутри корня; имя вне корня / абсолютное / `..` / symlink наружу → `outside_root` без содержимого; каталог без `specs/` и `.specify/` → `not_a_project` (FR-005, FR-010)

**Checkpoint**: выбор проекта по имени работает, путь защищён

## Phase 5: User Story 3 — Не угадывать проект (P2)

**Goal**: без имени при нескольких проектах — список, при нуле — «подходящих проектов нет»

**Independent Test**: два проекта без имени → оба пути, ничего не выбрано

- [x] T010 [US3] Wire `ambiguous`-ответы в tool `projects` в `server.py`: ≥2 кандидата без имени → `{"ambiguous": true, "projects": [пути]}`; 0 кандидатов → `{"ambiguous": true, "projects": []}` (FR-007)
- [x] T011 [US3] Unit test в `tests/unit/test_paths.py`: два проекта без имени → оба пути, ни один не выбран; пустой корень → пустой список без ошибки живости; symlink на каталог внутри корня → принимается (edge cases)

**Checkpoint**: неопределённость отдаётся агенту списком

## Phase 6: Polish

- [x] T012 [P] Update `README.md` разделом «Запуск и проверка» по `specs/001-shared-project-access/quickstart.md`
- [x] T013 Run `pytest` и `ruff check` — оба зелёные; убедиться, что `specs/` целевого проекта не изменялись (FR-009)

## Dependencies & Execution Order

- Phase 1 → Phase 2 → (US1 → US2 → US3) → Phase 6
- T003/T004 параллельны; T008 зависит от T003 и T005; тесты T007/T009/T011 после соответствующего кода

## Implementation Strategy

MVP = Phase 1–3 (сервер + сессии). Затем выбор проекта (US2) и список вместо выбора (US3).
