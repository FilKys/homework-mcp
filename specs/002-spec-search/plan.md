# Implementation Plan: Поиск по спецификациям

**Branch**: `main` (репозиторий с одной веткой, каталог спеки `002-spec-search`) | **Date**: 2026-12-09 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/002-spec-search/spec.md`

## Summary

Инструмент `spec_search` MCP-сервера ищет по документам спецификаций одного проекта: по номеру фичи (или имени каталога «номер-имя») ограничивает поиск каталогом фичи, иначе ищет слова построчно во всех поддерживаемых видах документов. Вид документа можно сузить; вид «открытые вопросы» возвращает только строки с маркером `[NEEDS CLARIFICATION]`. Ответ — список коротких попаданий (фича, путь, заголовок раздела, строка, фрагмент), не больше 20. Вся логика — в новом модуле `src/specserver/search.py` без состояния; `server.py` только регистрирует инструмент поверх `resolve_project` среза 001.

## Technical Context

**Language/Version**: Python 3.12

**Primary Dependencies**: `mcp` (FastMCP, Streamable HTTP) — только регистрация инструмента; логика поиска — стандартная библиотека

**Storage**: N/A (чтение файлов `.md` внутри выбранного проекта)

**Testing**: pytest (unit — tmp-каталог, integration — реальное ASGI-приложение через httpx)

**Target Platform**: Docker, база `python:3.12-slim`, порт хоста `127.0.0.1:8080`

**Project Type**: сервис (один контейнер)

**Performance Goals**: не формализованы; чтение построчное, без загрузки всего проекта в память

**Constraints**: только чтение; файл читается, если его реальный путь лежит внутри разрешённого корня; файл целиком не возвращается; не более 20 попаданий

**Scale/Scope**: один инструмент (`spec_search`); остальные инструменты срезов 003–005 не затрагиваются

## Constitution Check

Конституция — незаполненный шаблон, проектных врат не содержит. Действуют ограничения AGENTS.md/ARCHITECTURE.md: один репозиторий и ветка `main`, Spec Kit в `specs/`, образ без Node, без Docker-сокета, сервер не правит `specs/` и `.specify/` целевого проекта. Поиск только читает файлы. Нарушений нет.

## Project Structure

### Documentation (this feature)

```text
specs/002-spec-search/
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
├── search.py           # разбор запроса, обход документов, попадания, предел
└── server.py           # регистрация tool spec_search (существующий файл)
tests/
├── unit/
│   └── test_search.py
└── integration/
    └── test_spec_search.py
README.md               # строка об инструменте (существующий файл)
```

**Structure Decision**: один пакет `src/specserver`; поиск отделён от транспорта, как `paths.py`, чтобы тесты ходили в tmp-каталог без сети.

## Complexity Tracking

Незаполнено: нарушений конституции/ограничений нет.
