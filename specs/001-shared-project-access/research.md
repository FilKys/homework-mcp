# Phase 0: Research — 001-shared-project-access

## Decision: транспорт MCP — Streamable HTTP из пакета `mcp`
- **Decision**: FastMCP из официального пакета `mcp`, `stateless_http=False` — сессии различаются заголовком `Mcp-Session-Id`.
- **Rationale**: это штатный способ дать одному серверу много независимых сессий; ARCHITECTURE.md прямо называет `/mcp` и `Mcp-Session-Id`.
- **Alternatives considered**: SSE из старой версии транспорта (устарел), stdio (не даёт общий сервер для нескольких IDE).

## Decision: живость — отдельный HTTP-маршрут `/health`, а не MCP-вызов
- **Decision**: `GET /health` как маршрут Starlette рядом с `/mcp`; ответ — короткий JSON `{"status": "ok"}`.
- **Rationale**: FR-008 — на живость отвечать без поиска по спецификациям и без проверки проекта; compose опрашивает этот же URL. MCP-вызов для живости не нужен ни спекой, ни ARCHITECTURE.md.
- **Alternatives considered**: инструмент `ping` в MCP — дублировал бы маршрут и требовал сессию.

## Decision: разрешённый корень — переменная окружения `WORK_ROOT`, значение по умолчанию `/work`
- **Decision**: корень задаётся при старте через `WORK_ROOT`, по умолчанию `/work`.
- **Rationale**: FR-003 — корень задаёт окружение помощника, а не текст запроса; в compose том монтируется в `/work`.
- **Alternatives considered**: корень из аргумента запроса — запрещён FR-003.

## Decision: признак проекта — наличие каталога `specs/` или `.specify/`
- **Decision**: проверка `(dir / "specs").is_dir() or (dir / ".specify").is_dir()` после `resolve()`.
- **Rationale**: Assumptions спеки; только чтение структуры каталогов.
- **Alternatives considered**: поиск конфигов Spec Kit глубже — избыточно для среза.

## Decision: защита от выхода из корня — `Path.resolve()` и сравнение префикса
- **Decision**: имя проекта собирается как `(root / name).resolve()` и принимается только если начинается с `root.resolve()`; `os.path.isabs(name)` и `..` отбрасываются раньше.
- **Rationale**: FR-010 и edge cases: абсолютный путь, `..`, symlink за пределы корня — всё отклоняется без содержимого снаружи.
- **Alternatives considered**: ручной разбор компонентов пути вместо `resolve()` — решает то же, но хрупче против symlink.

## Decision: неопределённость проекта — ответ списком кандидатов
- **Decision**: если корень не проект, а внутри есть ≥2 проектов и имя не названо — вернуть список путей; если проектов нет — сообщение «подходящих проектов нет».
- **Rationale**: FR-006/FR-007 и User Story 3; выбор за агентом, не за помощником.
