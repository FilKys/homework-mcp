# Tasks: Прогон из белого списка

**Input**: Design documents from `/specs/005-run-allowed/`

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/mcp.md, quickstart.md

**Tests**: включены — проект проверяется `pytest` (см. plan.md, AGENTS.md «проверки зелёные»).

## Format: `[ID] [P?] [Story] Description`

- **[P]**: разные файлы, нет зависимости от незакрытых задач
- **[Story]**: US1 — запуск известной проверки, US2 — файл сужения, US3 — один прогон на проект

## Phase 1: Foundational

**Purpose**: каталог проверок, чтение файла сужения, блокировка проекта и запуск процесса в `run.py` — блокирует все истории

- [x] T001 Implement каталог проверок в `src/specserver/run.py`: константа — ровно две записи в порядке `pytest`, `ruff check`; имя записи — подпись для агента, команда — `argv` без оболочки: `pytest` → `(sys.executable, "-m", "pytest")`, `ruff check` → `(sys.executable, "-m", "ruff", "check")`; каталог не расширяется из файла проекта (FR-001, FR-002)
- [x] T002 Implement выбор записи в `src/specserver/run.py`: запрос обрезает пробелы по краям и сравнивается с именами каталога дословно; совпадения нет — отказ `rejected` с сообщением «имя не из каталога проверок: доступны pytest и ruff check», никакая команда не выполняется (FR-003, FR-007, SC-001)
- [x] T003 Implement чтение файла сужения в `src/specserver/run.py`: `<проект>/.specify/checks.json` — JSON-объект с ключом `enabled`, список строк, каждая — имя каталога, дубликатов нет; файла нет — обе проверки включены; лишнее имя, дубликат или неизвестный формат — отказ `rejected` с причиной в сообщении; файл только читается (FR-004)
- [x] T004 Implement блокировку проекта в `src/specserver/run.py`: словарь занятых проектов по разрешённому абсолютному пути; захват — проверка и вставка атомарно, отказ `busy` с сообщением «занято: по этому проекту уже идёт прогон»; освобождение — в `finally` при любом исходе; разные проекты не мешают друг другу (FR-005, FR-010, US3)
- [x] T005 Implement прогон в `src/specserver/run.py`: `asyncio.create_subprocess_exec` с `argv` записи, `cwd` — проект, без оболочки; `asyncio.wait_for` с пределом 120 с, по превышению `proc.kill()` и дождаться завершения, ответ `timeout`; вывод `stdout + stderr` конкатенацией, обрезка до 8000 символов суммарно с пометкой об обрезке и полем `truncated`; код возврата 0 → `ok`, не 0 → `failed` с текстом вывода; зависимости не ставятся, файлы проекта не меняются (FR-006, FR-008, FR-009)
- [x] T006 Implement точку входа `run_payload(check, project_path)` в `src/specserver/run.py`: порядок — выбор записи → файл сужения → блокировка → прогон; отказы до старта не захватывают блокировку; ответ по `contracts/mcp.md`: поля `status`, `check`, при прогоне `exit_code`, `output`, `truncated`, при отказах `message` (FR-001, FR-009)

## Phase 2: User Story 1 - Запустить известную проверку (Priority: P1) 🎯 MVP

**Purpose**: агент называет `pytest` или `ruff check` и получает итог; всё остальное отклоняется

- [x] T007 [US1] Unit test в `tests/unit/test_run.py`: фейковая проверка через tmp-проект — `pytest` с включённой записью даёт `ok` или `failed` с текстом вывода (US1-1, US1-2, SC-002); имена не из каталога (`make test`, `ruff check --fix`, `pytest -x`, пустая строка, режим наблюдения в тексте) дают `rejected` и не запускают процесс (US1-3, FR-003, FR-007, SC-001)
- [x] T008 [US1] Integration test в `tests/integration/test_run_allowed.py`: через реальное приложение `/mcp` — вызов `run_allowed` с `check="ruff check"` на tmp-проекте возвращает итог проверки; имя вне каталога — `rejected` (FR-001, FR-003)

## Phase 3: User Story 2 - Сузить список в проекте (Priority: P2)

**Purpose**: `.specify/checks.json` отключает запись каталога, но не добавляет новую

- [x] T009 [US2] Unit test в `tests/unit/test_run.py`: файл сужения `{"enabled": ["pytest"]}` — `ruff check` даёт `rejected`, `pytest` выполняется (US2-1); в файл вписано `make test` — запрос отклонён (US2-2); файла нет — обе проверки доступны (US2-3); `checks.json` не JSON / без ключа `enabled` / список не из строк / дубликат — `rejected` с объяснением (FR-004)
- [x] T010 [US2] Integration test в `tests/integration/test_run_allowed.py`: через реальное приложение — файл сужения отключает `pytest`, ответ `rejected`; после удаления файла проверка снова выполняется (FR-004, SC-004)

## Phase 4: User Story 3 - Один прогон на проект (Priority: P1)

**Purpose**: второй запрос к занятому проекту получает «занято»

- [x] T011 [US3] Unit test в `tests/unit/test_run.py`: медленная фейковая проверка держит блокировку — второй вызов того же проекта даёт `busy` и новый процесс не стартует (US3-1, SC-003); другой проект в это время выполняется (US3-2); после завершения первый или новый вызов снова выполняется (US3-3, FR-010); падение проверки освобождает проект (Edge Cases)
- [x] T012 [US3] Integration test в `tests/integration/test_run_allowed.py`: через реальное приложение — два параллельных вызова `pytest` одного проекта: один `ok`/`failed`, второй `busy` (FR-005, SC-003)

## Phase 5: Регистрация инструмента и проверка

**Purpose**: сервер отдаёт инструмент и документация сходится

- [x] T013 Register tool `run_allowed` в `src/specserver/server.py`: аргумент `check` (строка, обязательный) и `project`; проект разрешается через `resolve_project` среза 001, отказы проекта — как у `projects`; файловые операции и прогон — через `anyio.to_thread.run_sync` или нативный asyncio процесса; результат — `run_payload` (FR-001, FR-009)
- [x] T014 Обновить `README.md`: строка об аргументах `run_allowed`, каталоге `pytest`/`ruff check`, ответе и отказах
- [x] T015 Финальная проверка: `.venv/bin/pytest` и `.venv/bin/ruff check .` зелёные, ошибок `F401`/`F841` нет; по quickstart.md — имя вне каталога не запускает ничего, файл сужения работает, «занято» снимается после прогона

## Dependencies & Execution Order

### Phase Dependencies

- **Foundational (Phase 1)**: T001–T006 — блокирует все истории
- **US1 (Phase 2)**: после Phase 1
- **US2 (Phase 3)**: после Phase 1, независимо от US1 (но в том же модуле — по порядку)
- **US3 (Phase 4)**: после Phase 1
- **Phase 5**: после всех историй

### Parallel Opportunities

- T007, T009, T011 — разные секции одного файла `tests/unit/test_run.py`: писать по порядку фаз
- T001–T006 — один файл `run.py`, последовательные

## Implementation Strategy

- MVP: Phase 1 + US1 — уже даёт безопасный прогон двух проверок
- US2 и US3 добавляют сужение и блокировку поверх того же модуля
- Один файл логики (`run.py`) и два файла тестов — срезы не пересекаются по файлам

## Notes

- Тесты запускаются `.venv/bin/pytest`; медленные проверки в тестах — короткие `sleep`, чтобы не растягивать прогон
- Таймаут 120 с в тестах не ждём: функция пределов параметризуется, боевой предел — константа
