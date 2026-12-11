# Phase 0: Research — 007-call-log-config

## Decision: одна строка в stdout, не журнал фреймворка

- **Decision**: после вызова `print(..., flush=True)` одной строки. Префикс `specserver`, чтобы строку было видно рядом с `POST /mcp` от Uvicorn.
- **Rationale**: FR-001. Оператор смотрит вывод контейнера. Отдельный logging-конфиг Uvicorn легко теряет логгер без обработчика. `print` с flush попадает в тот же поток, что и access-лог.
- **Alternatives considered**: `logging.getLogger` — зависит от `dictConfig` Uvicorn. Писать access-middleware на сырой POST — на этом слое ещё нет имени инструмента, его достаёт FastMCP внутри вызова.

## Decision: исход по ключу `error` и по исключению

- **Decision**: `error`, если функция бросила исключение или вернула словарь с ключом верхнего уровня `error`. Иначе `success`. Исключение после строки пробрасывается.
- **Rationale**: FR-005 и FR-009. Отказы контракта сейчас не исключения, а `{"error": "..."}`. `ambiguous` и ответы `run_allowed` (`ok`, `failed`, `timeout`, `busy`, `rejected`) ключа `error` не имеют — это завершённый вызов.
- **Alternatives considered**: считать `run_allowed` `status=failed` ошибкой вызова — смешивает исход проверки и исход инструмента. Считать любой возврат JSON успехом — отказ `not_found` в консоли не отличить.

## Decision: маскировать `content` и секретные имена ключей

- **Decision**: рекурсивно. Ключ `content` (точное имя) заменяется на `{"omitted": N}`, N — число символов строки. Ключ, в котором без учёта регистра есть `password`, `secret`, `token`, `authorization`, `api_key`, `apikey`, `credential` или `private_key`, заменяется на `"***"`. Остальное печатается JSON с `ensure_ascii=False`.
- **Rationale**: FR-006 и FR-007. `spec_import` принимает до 2 МиБ текста. Секретных аргументов у текущих инструментов нет; правило нужно, чтобы строка их не напечатала, если появятся.
- **Alternatives considered**: выкидывать весь аргумент `files` — оператор не видит пути. Искать секреты внутри текста файла — файл в строку всё равно не кладётся.

## Decision: обёртка с `functools.wraps` на семи инструментах

- **Decision**: декоратор вокруг `projects`, `spec_search`, `story_pack`, `next_tasks`, `run_allowed`, `project_init`, `spec_import`. `functools.wraps` сохраняет сигнатуру, схему FastMCP не переписывать.
- **Rationale**: одно место маскирования. Инструменты по-прежнему возвращают те же словари.
- **Alternatives considered**: хук FastMCP `call_tool` — зависит от внутренностей пакета `mcp`. Дублировать print в каждом теле — легко забыть новый инструмент.

## Decision: `mcp.json` в корне, не в `.cursor/`

- **Decision**: файл `mcp.json` в корне репозитория с тем JSON, что уже в README (строки 16–24). README оставляет блок и пишет, что копия кладётся в `~/.cursor/mcp.json` или в `.cursor/mcp.json` проекта агента.
- **Rationale**: FR-011, FR-012, FR-013. Файл в `.cursor/mcp.json` этого репозитория IDE подхватила бы сама.
- **Alternatives considered**: только абзац README — отдельного файла нет, это как раз пробел. Каталог `examples/` — пользователь просил файл `mcp.json`.

## Decision: `.env.example` и подстановка в compose с прежними умолчаниями

- **Decision**: `.env.example` содержит `WORK_ROOT=/work` и `SPECKIT_SKELETON=/opt/speckit-skeleton`. В `docker-compose.yml` обе переменные задаются как `${WORK_ROOT:-/work}` и `${SPECKIT_SKELETON:-/opt/speckit-skeleton}`. Том `./work:/work` не меняется. Комментарий в примере: это пути контейнера.
- **Rationale**: FR-014 и FR-015. Сейчас `SPECKIT_SKELETON` есть в Dockerfile (`ENV`) и в `create_app`, в compose его нет. Без своего `.env` подстановка даёт те же значения. `.gitignore` уже игнорирует `.env` и не игнорирует `.env.example`.
- **Alternatives considered**: пример без правки compose — файл ни на что не влияет, человек думает, что смена `WORK_ROOT` в `.env` доходит до контейнера. Жёсткие литералы в compose оставить — тогда пример врут про способ переопределения.
