# Implementation Plan: Следующие незаблокированные задачи

**Branch**: `main` (репозиторий с одной веткой, каталог спеки `004-next-tasks`) | **Date**: 2026-12-10 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/004-next-tasks/spec.md`

## Summary

Инструмент `next_tasks` MCP-сервера отдаёт одним запросом очередь незакрытых задач фичи: пока в подготовке или фундаменте есть открытая задача — только их, иначе открытые задачи самой ранней незакрытой истории. Параллельные задачи (`[P]`) идут отдельной группой, путь файла — отдельным полем, ответ называет контрольную фазу и число закрытых задач в ней. Фича задаётся именем либо берётся из текущей ветки выбранного проекта на диске. Разбор `tasks.md` и `.git/HEAD` — в новом модуле `src/specserver/queue.py` без состояния; `server.py` только регистрирует инструмент поверх `resolve_project` среза 001. Инструмент ничего не пишет.

## Technical Context

**Language/Version**: Python 3.12

**Primary Dependencies**: `mcp` (FastMCP) — только регистрация инструмента; разбор — стандартная библиотека

**Storage**: N/A (чтение `tasks.md` каталога фичи и `.git/HEAD` проекта; только чтение)

**Testing**: pytest (unit — tmp-каталог, integration — реальное ASGI-приложение через httpx)

**Target Platform**: Docker, база `python:3.12-slim`, порт хоста `127.0.0.1:8080`

**Project Type**: сервис (один контейнер)

**Performance Goals**: не формализованы; читается один файл каталога фичи с пределом размера как у поиска

**Constraints**: только чтение; файлы вне проекта и symlink наружу не читаются; git не запускается; состояния сессии нет

**Scale/Scope**: один инструмент (`next_tasks`); инструменты 005 не затрагиваются

## Constitution Check

Конституция — незаполненный шаблон, врат не содержит. Действуют ограничения AGENTS.md/ARCHITECTURE.md: одна ветка `main`, Spec Kit в `specs/`, образ без Docker-сокета, сервер не правит `specs/` и `.specify/` целевого проекта. Инструмент только читает. Нарушений нет.

## Project Structure

### Documentation (this feature)

```text
specs/004-next-tasks/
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
├── queue.py            # разбор tasks.md на фазы и очередь, ветка проекта
└── server.py           # регистрация tool next_tasks (существующий файл)
tests/
├── unit/
│   └── test_queue.py
└── integration/
    └── test_next_tasks.py
README.md               # строка об инструменте (существующий файл)
```

**Structure Decision**: логика отделена от транспорта, как `search.py` и `pack.py`; каталог фичи, открытие файла и разбор строки задачи переиспользуются из `search.py` и `pack.py` — эти файлы не меняются.

## Complexity Tracking

Незаполнено: нарушений конституции/ограничений нет.
