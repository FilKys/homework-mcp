# Implementation Plan: Прогон из белого списка

**Branch**: `main` (репозиторий с одной веткой, каталог спеки `005-run-allowed`) | **Date**: 2026-12-11 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/005-run-allowed/spec.md`

## Summary

Инструмент `run_allowed` MCP-сервера запускает по имени из каталога поставки ровно две проверки: `pytest` и `ruff check`. Произвольная строка команды отклоняется до старта. Файл сужения `.specify/checks.json` выбранного проекта может только выключить записи каталога. На один проект — не больше одного идущего прогона; второй запрос получает «занято». Прогон ограничен по времени (120 с) и по длине вывода (8000 символов). Запуск — в новом модуле `src/specserver/run.py` через `asyncio.create_subprocess_exec` без оболочки; `server.py` регистрирует инструмент поверх `resolve_project` среза 001. Помощник не ставит зависимости и не меняет файлы спецификаций.

## Technical Context

**Language/Version**: Python 3.12

**Primary Dependencies**: `mcp` (FastMCP) — только регистрация инструмента; запуск процесса — стандартная библиотека (`asyncio.subprocess`)

**Storage**: N/A (чтение `.specify/checks.json` выбранного проекта; состояние занятости — в памяти процесса)

**Testing**: pytest (unit — tmp-каталог и фейковые «проверки», integration — реальное ASGI-приложение через httpx)

**Target Platform**: Docker, база `python:3.12-slim`, порт хоста `127.0.0.1:8080`; в образе есть `git`, `pytest`, `ruff`

**Project Type**: сервис (один контейнер)

**Performance Goals**: не формализованы; прогон ограничен пределом времени 120 с

**Constraints**: аргументы без оболочки; ничего не ставить перед прогоном; файлы `specs/` и `.specify/` целевого проекта не менять; вывод обрезается до 8000 символов суммарно

**Scale/Scope**: один инструмент (`run_allowed`); остальные инструменты не затрагиваются

## Constitution Check

Конституция — незаполненный шаблон, врат не содержит. Действуют ограничения AGENTS.md/ARCHITECTURE.md: одна ветка `main`, Spec Kit в `specs/`, образ без Node и Docker-сокета, запись в `specs/`/`.specify/` целевого проекта — только `project_init`/`spec_import`. Инструмент `run_allowed` ничего не пишет и записи каталога не расширяет. Нарушений нет.

## Project Structure

### Documentation (this feature)

```text
specs/005-run-allowed/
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
├── run.py              # каталог проверок, файл сужения, блокировка проекта, прогон
└── server.py           # регистрация tool run_allowed (существующий файл)
tests/
├── unit/
│   └── test_run.py
└── integration/
    └── test_run_allowed.py
```

**Structure Decision**: повторяет срезы 003–004 — логика в отдельном модуле, `server.py` только регистрирует инструмент. Зависимостей на модули 003–004 нет.

## Complexity Tracking

Заполнение не требуется: нарушений нет.
