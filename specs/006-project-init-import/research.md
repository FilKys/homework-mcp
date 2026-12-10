# Phase 0: Research — 006-project-init-import

## Decision: не вызывать CLI `specify` в контейнере

- **Decision**: каркас слота — копия каталога `skeleton/` из образа (`/opt/speckit-skeleton`): `.specify/` как у этого репозитория без git-расширения и без `feature.json`, пустой `specs/`.
- **Rationale**: в образе нет сетевого `specify init`; шаблоны уже есть в репозитории MCP; git-ветка не создаётся.
- **Alternatives considered**: ставить specify-cli в образ — лишний рантайм и сеть. Генерировать `.specify` руками из нуля — легко разъехаться с шаблонами.

## Decision: два инструмента, слот не через `resolve_project`

- **Decision**: `project_init` и `spec_import`; имя слота — один сегмент `[A-Za-z0-9._][A-Za-z0-9._-]*`. Пока слота нет, `resolve_project` вернул бы `not_a_project`.
- **Rationale**: спека разделяет «спек нет» и «спеки передать файлами». Существующий `projects` по-прежнему только читает.
- **Alternatives considered**: один инструмент с опциональным `files` — те же ветки, хуже для агента. Писать в корень `/work` без слота — ломает несколько проектов в одном томе.

## Decision: все-или-ничего через staging и смену каталогов

- **Decision**: полный будущий вид `specs/` и `.specify/` собирается во временном дереве внутри слота (скрытый каталог). После успеха `os.replace` подменяет `specs` и `.specify`. Любая ошибка до replace — удалить staging, диск слота как был.
- **Rationale**: FR-008. Пофайловый `open`+`write` оставляет половину набора при сбое на втором файле.
- **Alternatives considered**: транзакция ОС на два rename не атомарна как одна; для этого среза двух replace после полного staging достаточно. Копирование всего слота на каждое добавление одного файла приемлемо при размере спецификаций.

## Decision: перенос только `specs/` и `.specify/`

- **Decision**: нормализованный posix-путь должен начинаться с `specs/` или `.specify/` и не содержать `..`, нулевой байт, абсолютный префикс.
- **Rationale**: FR-005/FR-006. Иначе в том попадут `.env` и исходники.
- **Alternatives considered**: принимать любой относительный путь — слишком широко.

## Decision: замок на слот в процессе сервера

- **Decision**: `asyncio.Lock` на канонический путь слота; словарь замков под одним мета-замком. Второй `project_init`/`spec_import` того же слота сразу `{"error":"busy"}`.
- **Rationale**: FR-009. Чтение (`spec_search`) замок не берёт.
- **Alternatives considered**: flock на файл — сложнее в тестах; глобальный замок на весь `/work` — лишняя сериализация разных слотов.

## Decision: повторный init — отказ без записи

- **Decision**: если `(slot/specs).is_dir()` или `(slot/.specify).is_dir()` — `already_initialized`.
- **Rationale**: FR-003. Не удалять фичи.
- **Alternatives considered**: `replace=true` — не в спеке.

## Decision: живое чтение диска без индекса

- **Decision**: импорт не строит отдельную базу. `spec_search` как сейчас читает файлы. Совпадение тома с IDE — FR-011 без нового кода поиска.
- **Rationale**: отдельный индекс устареет относительно диска.
- **Alternatives considered**: watch/inotify — нет в образе как требования, агент и так пишет на тот же диск.
