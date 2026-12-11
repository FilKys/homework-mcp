# Data Model — 007-call-log-config

Новых сущностей на диске нет. Ниже — то, что попадает в одну строку вывода и в два файла-примера.

## Запись вызова

Одна строка на один вызов инструмента. В ответ клиенту не входит.

| Поле | Правило |
| --- | --- |
| `tool` | имя функции инструмента: `projects`, `spec_search`, `story_pack`, `next_tasks`, `run_allowed`, `project_init`, `spec_import` |
| `status` | `success` или `error` |
| `args` | JSON-объект аргументов после маскирования, `ensure_ascii=False` |

`status = error`, если вызов бросил исключение или вернул `dict` с ключом верхнего уровня `error`. Иначе `success`.

Не создают запись: `GET /health`, `initialize`, `notifications/initialized`, `tools/list`.

## Маскирование аргументов

Обход вложенных объектов и списков.

| Ключ | Замена |
| --- | --- |
| точно `content` | `{"omitted": N}`, N — `len(value)`, если value — `str`; иначе `len(str(value))` |
| имя содержит без учёта регистра `password`, `secret`, `token`, `authorization`, `api_key`, `apikey`, `credential` или `private_key` | строка `***` |
| прочие | значение как есть |

Правило `content` проверяется раньше секретных имён. Ключ `path` не секрет и не тело файла.

## Файл-пример подключения

Файл `mcp.json` в корне репозитория. Содержимое — в [contracts/examples.md](contracts/examples.md). IDE этот путь не читает.

## Файл-пример окружения

Файл `.env.example` в корне.

| Имя | Значение по умолчанию | Смысл |
| --- | --- | --- |
| `WORK_ROOT` | `/work` | разрешённый корень внутри контейнера |
| `SPECKIT_SKELETON` | `/opt/speckit-skeleton` | каталог каркаса внутри контейнера |

Своего `.env` в репозитории нет. Без него compose подставляет те же два значения. Том остаётся `./work` → `/work`.
