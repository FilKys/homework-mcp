# Контракт MCP — срез 006 (инициализация и перенос)

Инструменты пишут только в `WORK_ROOT/<slot>/`. Отказы проекта для **существующего** `project` у других инструментов не меняются. Эти два инструмента **не** вызывают `resolve_project` до появления маркеров: слот задаётся полем `slot`.

## `project_init`

```jsonc
{
  "name": "project_init",
  "arguments": { "slot": "<односегментное имя>" }
}
```

### Успех

```jsonc
{ "selected": "my-app", "initialized": true, "written": [".specify/", "specs/"] }
```

После этого `projects` с `project: "my-app"` выбирает слот (есть `.specify/` и `specs/`).

### Отказы

```jsonc
{"error": "already_initialized", "slot": "my-app"}
{"error": "invalid_slot", "message": "имя слота: один сегмент без / и .."}
{"error": "outside_root"}
{"error": "busy"}
{"error": "write_failed", "message": "<кратко>"}
```

## `spec_import`

```jsonc
{
  "name": "spec_import",
  "arguments": {
    "slot": "my-app",
    "files": [
      { "path": "specs/001-demo/spec.md", "content": "# Feature …" },
      { "path": ".specify/memory/constitution.md", "content": "# …" }
    ]
  }
}
```

Если слота нет или нет каркаса — сначала тот же каркас, что у `project_init`, затем набор. Файлы запроса перекрывают одноимённые файлы каркаса и прежнего слота. Файлы слота, которых нет в `files`, сохраняются (staging копирует текущие `specs/` и `.specify/`, затем накладывает набор).

### Успех

```jsonc
{ "selected": "my-app", "initialized": false, "written": ["specs/001-demo/spec.md", ".specify/memory/constitution.md"] }
```

`initialized: true`, если в этом запросе каркас создавался с нуля.

### Отказы

```jsonc
{"error": "empty_files"}
{"error": "invalid_path", "path": "src/main.py"}
{"error": "duplicate_path", "path": "specs/001-demo/spec.md"}
{"error": "too_large", "path": "specs/001-demo/spec.md"}
{"error": "invalid_slot", "message": "…"}
{"error": "outside_root"}
{"error": "busy"}
{"error": "write_failed", "message": "…"}
```

При любом отказе набора файлы на диске совпадают с состоянием до запроса.

## Занятость

Пока `project_init` или `spec_import` держат слот, второй такой вызов **того же** `slot` возвращает `busy` и не ждёт. Другой слот не блокируется. `spec_search` / `projects` не блокируются.

## Порядок отказов

1. `invalid_slot` / `outside_root`
2. `busy`
3. `already_initialized` (только init)
4. `empty_files` / `invalid_path` / `duplicate_path` / `too_large` (только import, до записи)
5. `write_failed`
