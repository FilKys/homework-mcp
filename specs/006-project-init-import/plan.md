# Implementation Plan: Инициализация проекта и перенос спецификаций

**Branch**: `main` (репозиторий с одной веткой, каталог спеки `006-project-init-import`) | **Date**: 2026-12-10 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/006-project-init-import/spec.md`

## Summary

Два MCP-инструмента пишут только внутрь слота под `WORK_ROOT`: `project_init` создаёт каркас Spec Kit (`.specify/` + пустой `specs/`) без git-ветки; `spec_import` принимает набор `{path, content}` и записывает файлы только под `specs/` и `.specify/`. Набор применяется со staging и сменой каталогов, при ошибке слот не меняется. На слот — одна запись. Чтение (`spec_search` и остальные) по-прежнему смотрит диск: если том совпадает с репозиторием IDE, новый файл фичи виден без импорта. Модуль `src/specserver/store.py`; `server.py` регистрирует инструменты и держит замок. Каркас копируется из запечённого в образ каталога шаблонов (этот репозиторий `.specify/` без `feature.json`), CLI `specify` в контейнере не запускается.

## Technical Context

**Language/Version**: Python 3.12

**Primary Dependencies**: `mcp` (FastMCP) — регистрация инструментов; запись — стандартная библиотека (`pathlib`, `tempfile`, `os.replace`)

**Storage**: файлы слота под `WORK_ROOT/<slot>/` (`.specify/`, `specs/`)

**Testing**: pytest (unit — tmp-корень как `WORK_ROOT`; integration — ASGI `/mcp`)

**Target Platform**: Docker `python:3.12-slim`, `127.0.0.1:8080`

**Project Type**: сервис (один контейнер)

**Performance Goals**: один набор ≤ разумного числа текстовых файлов; файл > 2 МиБ отклоняется до записи

**Constraints**: только относительное односегментное имя слота; нет `..` и абсолютных путей; нет git-веток; нет записи вне слота; CLI Spec Kit не вызывается

**Scale/Scope**: два инструмента; поиск, пакет, очередь и `projects` не меняют семантику чтения; `run_allowed` не затрагивается

## Constitution Check

Конституция — незаполненный шаблон. Действуют AGENTS.md/ARCHITECTURE.md: одна ветка `main`; писать в чужой произвольный путь нельзя. Срез **снимает** прежний запрет «сервер не правит specs/.specify» **только** для слота под `WORK_ROOT` и только для этих двух инструментов. В Polish обновить одну фразу в AGENTS.md и ARCHITECTURE.md. Git-расширение по-прежнему не подключается. Нарушений, требующих Complexity Tracking, нет.

## Project Structure

### Documentation (this feature)

```text
specs/006-project-init-import/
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
├── store.py            # каркас, валидация путей, staging, запись
└── server.py           # tools project_init и spec_import, замок на слот
skeleton/               # каркас Spec Kit для копирования в слот (без feature.json)
Dockerfile              # COPY skeleton → /opt/speckit-skeleton
tests/
├── unit/
│   └── test_store.py
└── integration/
    └── test_store_tools.py
README.md
AGENTS.md
ARCHITECTURE.md
```

**Structure Decision**: запись отделена от транспорта, как `search.py`. `paths.py` не расширяется смыслом записи: выбор существующего проекта остаётся чтением. Новый слот ещё не проект — его имя проверяет `store.py`.

## Complexity Tracking

Незаполнено: нарушений нет.
