# Tasks: Следующие незаблокированные задачи

**Input**: Design documents from `/specs/004-next-tasks/`

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/mcp.md, quickstart.md

**Tests**: включены — проект проверяется `pytest` (см. plan.md, AGENTS.md «проверки зелёные»).

## Format: `[ID] [P?] [Story] Description`

- **[P]**: разные файлы, нет зависимости от незакрытых задач
- **[Story]**: US1 — очередь по имени фичи, US2 — фича из имени ветки

## Phase 1: Foundational

**Purpose**: разбор `tasks.md` и построение очереди в `queue.py` — блокирует обе истории

- [x] T001 Implement чтение `tasks.md` в `src/specserver/queue.py`: каталог фичи по `_feature_dirs` из `search.py`, файл читается через `_openable` (обычный файл внутри проекта, не больше 2 МиБ; symlink наружу — как у отсутствующего файла); строки задач разбираются `_parse_task_line` из `pack.py`; поле `file` — первый путь файла в тексте или `""` (FR-007)
- [x] T002 Implement разбор фаз в `src/specserver/queue.py`: фазу начинает только заголовок `## Phase <N>: <подпись>`; заголовки `###` фазу не начинают; задачи до первого заголовка относятся к `setup`; подпись без учёта регистра, начинающаяся с `setup`, `foundational`, `подготовк` или `фундамент`, — ранняя фаза с `id` `setup` или `foundational`; любая другая — история с `id` `US<n>` (из `User Story <n>` в подписи) или `phase-<N>`; порядок историй — порядок в документе; фаза без задач считается закрытой (FR-004, FR-005)
- [x] T003 Implement очередь в `src/specserver/queue.py`: пока в ранней фазе (по порядку документа) есть неотмеченная задача — только её открытые задачи; иначе открытые задачи первой незакрытой истории; отмеченные задачи и задачи прочих фаз не входят; задачи с `[P]` идут в `parallel`, остальные в `tasks`, каждая строка ровно `{id, text, parallel, file, phase}`; `checkpoint = {id, title, done, total}` по фазе очереди; открытых задач нет — `done: true`, пустые `tasks` и `parallel`, `checkpoint` последней фазы и `message` с её идентификатором; фаз нет — `checkpoint: null` (FR-004, FR-005, FR-006, FR-008)
- [x] T004 Implement чтение текущей ветки в `src/specserver/queue.py`: имя берётся из `<проект>/.git/HEAD` вида `ref: refs/heads/<имя>` через `_openable` (только чтение файла, git не запускается, состояния сессии нет); файл отсутствует, недоступен, detached HEAD или имя ветки не вида `<число>-<слова>` — причина отказа `branch_unreadable`, `no_branch` или `branch_not_feature`; имя ветки → каталог фичи: единственный каталог `specs/` с этим числом, при нескольких — каталог с точно таким именем, иначе `ambiguous_feature` (FR-002, FR-003, FR-009, GAP-1)
- [x] T005 Implement точку входа `queue_payload(feature, project_path, project_name)` в `src/specserver/queue.py`: непустое `feature` вида «номер» / «номер-имя» → фича по каталогу (`source="name"`, `branch=""`); вид нарушен или каталога нет → `{"error": "not_found", "message": "фича не найдена: <feature>"}`; несколько каталогов с номером → `ambiguous_feature`; пустое `feature` (пустая строка, `None`, пробелы) → фича из ветки (`source="branch"`), отказ ветки → `{"error": "feature_required", "reason": <причина>, "message": "назовите фичу: …"}`; успех — `{project, feature, kind="next_tasks", source, branch, checkpoint, tasks, parallel, done, message}` по `contracts/mcp.md` (FR-001, FR-003, FR-008)
- [x] T006 [US1] Unit test в `tests/unit/test_queue.py`: `tasks.md` с фазами `Setup`, `Foundational` и двумя историями; при открытой задаче подготовки ответ содержит только её (`tasks`/`parallel` без задач других фаз, SC-001); при закрытых ранних фазах — только открытые задачи первой незакрытой истории (SC-002); задача отмеченной внутри ещё открытой истории не входит; `[P]`-задачи целиком в `parallel` (SC-003); путь файла в поле `file`, без пути — `""`; `checkpoint.done`/`total`; все отмечены — `done: true` и последняя фаза; задачи до первого заголовка — `setup`; заголовок `###` не начинает фазу; отказы `not_found`, `ambiguous_feature`; фикстуры — по `.specify/templates/tasks-template.md`
- [x] T007 [US2] Unit test в `tests/unit/test_queue.py`: проект с `.git/HEAD` → очередь по ветке (`source="branch"`); два вызова без состояния дают одну очередь; ветка без совпадения, `.git/HEAD` отсутствует, detached HEAD, `.git` — файл или symlink наружу, ветка с `/` → `feature_required` с причиной; два каталога с одним числом → `ambiguous_feature`, точное совпадение имени — успех (GAP-1); фикстуры — по шаблону Spec Kit

## Phase 2: User Story 1 - Очередь по имени фичи (Priority: P1) 🎯 MVP

**Purpose**: агент получает по одному ответу очередь фичи

- [x] T008 Register tool `next_tasks` в `src/specserver/server.py`: аргументы `feature` (необязательный: номер фичи, «номер-имя» или пусто — тогда текущая ветка проекта) и `project`; проект разрешается через `resolve_project` среза 001, отказы проекта — как у `projects`; файловые операции — через `anyio.to_thread.run_sync`; результат — `queue_payload` (FR-001, FR-009)
- [x] T009 Integration test в `tests/integration/test_next_tasks.py`: через реальное приложение `/mcp` — очередь по имени фичи, очередь по ветке, `feature_required`, `not_found`, `ambiguous_feature`, отказы проекта, две сессии одного проекта получают одну очередь (FR-009, SC-004)
- [x] T010 Обновить `README.md`: строка об аргументах `next_tasks`, ответе и отказах

## Phase 3: Проверка

**Purpose**: срез готов к коммиту

- [x] T011 Финальная проверка: `.venv/bin/pytest` и `.venv/bin/ruff check .` зелёные, ошибок `F401`/`F841` нет; вызов на реальных спеках 001–004 даёт верную очередь
