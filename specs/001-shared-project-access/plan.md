# Implementation Plan: Общий доступ к проектам со спецификациями

**Branch**: `001-shared-project-access` | **Date**: 2026-12-09 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/001-shared-project-access/spec.md`

## Summary

MCP-сервер (Streamable HTTP), который обслуживает несколько сессий агента одновременно, видит только разрешённый корень (`/work`), умеет выбрать проект со спецификациями по относительному пути (или сам корень, или список кандидатов, когда имя не названо), отвечает на сигнал живости через `GET /health` и не изменяет файлы спецификаций. Срез 001 даёт каркас сервера и общую логику выбора проекта, которой будут пользоваться инструменты срезов 002–005.

## Technical Context

**Language/Version**: Python 3.12

**Primary Dependencies**: `mcp` (FastMCP, Streamable HTTP), `uvicorn`, `starlette` (маршрут `/health` рядом с `/mcp`)

**Storage**: N/A (только чтение каталогов)

**Testing**: pytest

**Target Platform**: Docker, база `python:3.12-slim`, порт хоста `127.0.0.1:8080`

**Project Type**: сервис (один контейнер)

**Performance Goals**: N/A для среза (два параллельных запроса не перемешивают ответы)

**Constraints**: чтение только внутри `/work`; symlink-escape отклоняется; файлы спецификаций не изменяются

**Scale/Scope**: 4 инструмента в проекте в целом; в срезе 001 — каркас + разрешение проекта

## Constitution Check

Конституция — незаполненный шаблон, проектных врат не содержит. Действуют ограничения AGENTS.md/ARCHITECTURE.md: один репозиторий, `main`, Spec Kit в `specs/`, образ без Node, без Docker-сокета, зависимости целевого проекта в образ не входят. Нарушений нет.

## Project Structure

### Documentation (this feature)

```text
specs/001-shared-project-access/
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   └── mcp.md
└── tasks.md
```

### Source Code (repository root)

```text
src/specserver/
├── __init__.py
├── __main__.py        # запуск: uvicorn + streamable HTTP
├── server.py          # FastMCP, маршруты /mcp и /health
├── paths.py           # разрешённый корень, выбор проекта, защита от выхода из корня
└── health.py          # сигнал живости без поиска по спецификациям
Dockerfile
docker-compose.yml
pyproject.toml
tests/
├── unit/
└── integration/
```

**Structure Decision**: один пакет `src/specserver`; логика пути отделена от транспорта, чтобы тесты ходили в tmp-каталог без сети.

## Complexity Tracking

Незаполнено: нарушений конституции/ограничений нет.
