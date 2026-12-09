# Implementation Plan: Пакет одной истории

**Branch**: `main` (репозиторий с одной веткой, каталог спеки `003-story-pack`) | **Date**: 2026-12-09 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/003-story-pack/spec.md`

## Summary

Инструмент `story_pack` MCP-сервера отдаёт по одному запросу либо оглавление фичи (истории с приоритетом, требования, критерии успеха, число открытых задач, открытые вопросы), либо один рабочий кусок: историю с приоритетом, отдельной проверкой, сценариями «дано / когда / тогда» и граничными случаями, требование, критерий успеха или задачу — вместе с требованиями и критериями, чьи номера встречаются в тексте, и строками задач. Разбор `spec.md` и `tasks.md` — в новом модуле `src/specserver/pack.py` без состояния; `server.py` только регистрирует инструмент поверх `resolve_project` среза 001. Инструмент ничего не пишет.

## Technical Context

**Language/Version**: Python 3.12

**Primary Dependencies**: `mcp` (FastMCP) — только регистрация инструмента; разбор — стандартная библиотека

**Storage**: N/A (чтение `spec.md`, `plan.md`, `tasks.md` каталога фичи; только чтение)

**Testing**: pytest (unit — tmp-каталог, integration — реальное ASGI-приложение через httpx)

**Target Platform**: Docker, база `python:3.12-slim`, порт хоста `127.0.0.1:8080`

**Project Type**: сервис (один контейнер)

**Performance Goals**: не формализованы; читаются три файла каталога фичи с пределом размера как у поиска

**Constraints**: только чтение; файлы вне проекта и symlink наружу не читаются; идентификатор без текста — отказ «не найдено», а не соседний раздел

**Scale/Scope**: один инструмент (`story_pack`); инструменты 004–005 не затрагиваются

## Constitution Check

Конституция — незаполненный шаблон, врат не содержит. Действуют ограничения AGENTS.md/ARCHITECTURE.md: одна ветка `main`, Spec Kit в `specs/`, образ без Node и Docker-сокета, сервер не правит `specs/` и `.specify/` целевого проекта. Инструмент только читает. Нарушений нет.

## Project Structure

### Documentation (this feature)

```text
specs/003-story-pack/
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
├── pack.py             # разбор spec.md и tasks.md, оглавление и пакет
└── server.py           # регистрация tool story_pack (существующий файл)
tests/
├── unit/
│   └── test_pack.py
└── integration/
    └── test_story_pack.py
README.md               # строка об инструменте (существующий файл)
```

**Structure Decision**: логика отделена от транспорта, как `search.py`; открытие файлов и поиск каталога фичи используются из `search.py` (`_feature_dirs`, `_openable`, `_MARKER_PREFIX`) — `search.py` не меняется.

## Complexity Tracking

Незаполнено: нарушений конституции/ограничений нет.
