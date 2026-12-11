# Контракт строки вызова — срез 007

Одна строка в stdout после вызова инструмента, с flush. Ответ MCP не меняется.

## Форма

```text
specserver tool=<имя> status=<success|error> args=<json>
```

`<json>` — объект аргументов после маскирования из [data-model.md](../data-model.md). Пробел в значении не разрывает разбор: всё после `args=` до конца строки — один JSON.

Пример успешного поиска:

```text
specserver tool=spec_search status=success args={"query":"001","kind":null,"project":"short-form"}
```

Пример отказа:

```text
specserver tool=project_init status=error args={"slot":"../escape"}
```

Пример переноса, тело файла скрыто:

```text
specserver tool=spec_import status=success args={"slot":"my-app","files":[{"path":"specs/001-demo/spec.md","content":{"omitted":24}}]}
```

## Исход

| Что вернул инструмент | status |
| --- | --- |
| словарь без ключа верхнего уровня `error`, в том числе `{"ambiguous": true, ...}` | `success` |
| `run_allowed`: `status` равен `ok`, `failed`, `timeout`, `busy` или `rejected` | `success` |
| словарь с ключом верхнего уровня `error` (`not_found`, `outside_root`, `invalid_slot`, `busy`, `write_failed` и остальные отказы контракта) | `error` |
| исключение | `error`, затем исключение пробрасывается |

Тело ответа в строку не входит.

## Что не пишется

`GET /health`, `initialize`, `notifications/initialized`, `tools/list`.
