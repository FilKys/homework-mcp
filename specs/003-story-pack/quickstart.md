# Quickstart: Пакет одной истории

Запуск: `docker compose up --build`, MCP — `http://127.0.0.1:8080/mcp`.

```jsonc
// оглавление фичи
{"name": "story_pack", "arguments": {"feature": "003"}}
// одна история
{"name": "story_pack", "arguments": {"feature": "003-story-pack", "story": "US1"}}
// одна задача
{"name": "story_pack", "arguments": {"feature": "003", "task": "T012"}}
```

Проверки: `.venv/bin/pytest` и `.venv/bin/ruff check .`.
