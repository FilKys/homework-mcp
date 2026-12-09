# Quickstart — 002-spec-search

## Предпосылки

- Сервер среза 001 собран (`docker compose up --build`), MCP — `http://127.0.0.1:8080/mcp`.
- В томе `/work` лежит проект со `specs/`, в нём минимум две фичи (`specs/001-…`, `specs/002-…`).

## Проверка вручную (tools/call `spec_search`)

1. **По номеру**: `{"query": "001"}` — все `path` начинаются с `specs/001-…`, попаданий из `002-…` нет.
2. **Нет номера**: `{"query": "999"}` — `hits: []`.
3. **По словам**: `{"query": "<слово из одного требования>"}` — одно попадание с `heading`, `line`, `fragment` короче файла.
4. **Нет слов**: `{"query": "zzz-нет-такого-слова"}` — `hits: []`.
5. **Вид**: `{"query": "001", "kind": "tasks"}` — только `tasks.md`.
6. **Открытые вопросы**: `{"kind": "open_questions"}` — только строки с `[NEEDS CLARIFICATION]`, `open_question: true`.
7. **Предел**: слово, которое встречается много раз — `len(hits) <= 20`.
8. **Пустой запрос**: `{"query": "  "}` — `error: empty_query`.

## Тесты

```bash
pytest
ruff check .
```

Контракт — в [contracts/mcp.md](contracts/mcp.md).
