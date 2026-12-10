# Quickstart — 006-project-init-import

## Предпосылки

- Сервер срезов 001–004: `docker compose up --build`, MCP `http://127.0.0.1:8080/mcp`.
- Том `WORK_ROOT` доступен на запись.

## Проверка вручную

1. **Init**: `project_init` с `slot: "demo"`. `projects` с `project: "demo"` возвращает `selected`. Повторный init того же слота — `already_initialized`.
2. **Import**: `spec_import` с одним `specs/001-demo/spec.md`. `spec_search` с `query: "001"` и `project: "demo"` даёт попадание в этот файл.
3. **Набор с плохим путём**: второй файл `../secret` или `src/a.py` — `invalid_path`, на диске нет первого файла набора, если его не было раньше.
4. **Тот же диск**: положить ещё `specs/002-pay/spec.md` в слот без import — `spec_search` `002` находит фичу.
5. **Занято**: два одновременных `spec_import` одного слота — один успех, другой `busy`.

## Тесты

```bash
.venv/bin/pytest tests/unit/test_store.py tests/integration/test_store_tools.py -q
.venv/bin/ruff check .
```

Контракт: [contracts/mcp.md](contracts/mcp.md).
