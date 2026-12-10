# Quickstart: Следующие незаблокированные задачи

Запуск: `docker compose up --build`, MCP — `http://127.0.0.1:8080/mcp`.

```jsonc
// очередь по имени фичи
{"name": "next_tasks", "arguments": {"feature": "004"}}
// очередь по текущей ветке проекта (ветка 004-next-tasks)
{"name": "next_tasks", "arguments": {"feature": ""}}
```

Проверки: `.venv/bin/pytest` и `.venv/bin/ruff check .`.
