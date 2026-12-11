# Implementation Plan: Журнал вызова и примеры подключения

**Branch**: `main` (репозиторий с одной веткой, каталог спеки `007-call-log-config`) | **Date**: 2026-12-11 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/007-call-log-config/spec.md`

## Summary

Каждый из семи инструментов печатает в stdout одну строку: имя, обезличенные аргументы, `success` или `error`. Отказ контракта — словарь с ключом верхнего уровня `error`. Неуспех `run_allowed` и `ambiguous` остаются `success`. Текст `content` и значения секретных ключей в строку не попадают. Ответы инструментов не меняются. В корне репозитория появляются `mcp.json` и `.env.example`; README на них ссылается. Compose передаёт `WORK_ROOT` и `SPECKIT_SKELETON` с теми же значениями по умолчанию, что уже действуют.

## Technical Context

**Language/Version**: Python 3.12

**Primary Dependencies**: `mcp` (FastMCP) — регистрация инструментов; журнал — стандартная библиотека (`print`, `json`, `functools.wraps`)

**Storage**: нет. Пример окружения — файл в корне, не читается сервером сам

**Testing**: pytest (unit — маскирование строки; integration — ASGI `tools/call` и захваченный stdout)

**Target Platform**: Docker `python:3.12-slim`, вывод контейнера, `127.0.0.1:8080`

**Project Type**: сервис (один контейнер) плюс два файла-примера в корне

**Performance Goals**: одна короткая строка на вызов; тело файла до 2 МиБ в строку не копируется

**Constraints**: схема инструментов и JSON ответов не меняются; `GET /health`, `initialize` и `tools/list` не логируются; `.env` не коммитится; git-ветка не создаётся

**Scale/Scope**: обёртка семи существующих инструментов; новых инструментов нет

## Constitution Check

Конституция — незаполненный шаблон. Действуют AGENTS.md и ARCHITECTURE.md: одна ветка `main`; сервер по-прежнему не пишет чужие `specs/` и `.specify/` вне слота. Этот срез запись слота не трогает. В Polish — одна фраза в ARCHITECTURE.md и отсылки в README. Git-расширение не подключается. Нарушений, требующих Complexity Tracking, нет.

*Повтор после дизайна*: контракт строки и файлы-примеры не расширяют запись на диск слота. Гейт проходит.

## Project Structure

### Documentation (this feature)

```text
specs/007-call-log-config/
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   ├── call-log.md
│   └── examples.md
└── tasks.md
```

### Source Code (repository root)

```text
src/specserver/
├── calllog.py          # маскирование и одна строка
└── server.py           # обёртка семи инструментов
tests/
├── unit/
│   └── test_calllog.py
└── integration/
    └── test_call_log.py
mcp.json                # пример подключения, IDE его сама не читает
.env.example            # WORK_ROOT и SPECKIT_SKELETON
docker-compose.yml      # те же значения через подстановку
README.md
ARCHITECTURE.md
```

**Structure Decision**: маскирование отдельно от транспорта, как `search.py` отдельно от `server.py`. Обёртка стоит на функциях инструментов внутри `create_app`, чтобы строка появлялась и из ASGI-теста. Access-лог Uvicorn не заменяется.

## Complexity Tracking

Незаполнено: нарушений нет.
