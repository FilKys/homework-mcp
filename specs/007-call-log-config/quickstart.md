# Quickstart — 007-call-log-config

## Предпосылки

- Сервер срезов 001–006 собран: `docker compose up --build`.
- MCP: `http://127.0.0.1:8080/mcp`. Живость: `curl -s http://127.0.0.1:8080/health` → `{"status":"ok"}`.

## Проверка вручную

1. **Успех**: вызвать `projects` или `spec_search`. В логе контейнера одна строка `specserver tool=<имя> status=success args=...`. Строка `POST /mcp` может остаться рядом; имя инструмента читается из строки `specserver`.
2. **Отказ**: `project_init` со слотом `../escape`. Строка с `status=error`. Клиент получает прежний отказ `invalid_slot`.
3. **Перенос**: `spec_import` с непустым `content`. В строке есть `path` и `content` как `{"omitted": N}`. Текста файла в логе нет.
4. **Пример IDE**: в корне есть `mcp.json` с URL `http://127.0.0.1:8080/mcp`. README говорит скопировать его в `~/.cursor/mcp.json` или в `.cursor/mcp.json` проекта агента.
5. **Пример окружения**: `.env.example` содержит `WORK_ROOT=/work` и `SPECKIT_SKELETON=/opt/speckit-skeleton`. Запуск без своего `.env` по-прежнему отвечает `{"status":"ok"}` на `/health`.

Контракты: [contracts/call-log.md](contracts/call-log.md), [contracts/examples.md](contracts/examples.md).

## Тесты

```bash
.venv/bin/pytest tests/unit/test_calllog.py tests/integration/test_call_log.py -q
.venv/bin/ruff check .
```
