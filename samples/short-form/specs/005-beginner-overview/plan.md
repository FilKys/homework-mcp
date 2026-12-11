# Implementation Plan: Описание проекта для новичка

**Branch**: `005-beginner-overview` | **Date**: 2026-12-06 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `/specs/005-beginner-overview/spec.md`

**Note**: This template is filled in by the `/speckit-plan` command; its definition describes the execution workflow.

## Summary

Один короткий текст на русском для инженера, который впервые открыл репозиторий: продукт, стек, карта каталогов, отсылка к запуску, признаки жизни и судьба ответов. Порядок Spec Kit, роли агентов и git в этот текст не входят.

Технический подход: не новое поведение приложения. Текст — раздел «Для новичка» в корневом `AGENTS.md`. Уже лежащий там текст для нетехнического читателя заменяется. Факты продукта — из [specs/001-mini-form/spec.md](../001-mini-form/spec.md). Стек и пути — из репозитория (`frontend/package.json`, `backend/build.gradle.kts`, `docker-compose.yml`). Запуск не копируется: одна фраза на [README.md](../../README.md). Обратная ссылка в README уже есть; если она совпадает с контрактом, её не трогают. Сам текст этим планом не пишется: его даст `/speckit-implement` после обновлённых задач.

## Technical Context

**Language/Version**: Markdown на русском. Стек приложения, который текст называет: TypeScript / React / Vite на странице; Kotlin / Spring Boot на приёме ответов; Docker Compose для запуска.

**Primary Dependencies**: нет новых. Читатель — инженер; чтобы понять текст, приложение поднимать не нужно.

**Storage**: файл `AGENTS.md` в корне (замена раздела). `README.md` — только если обратная ссылка не совпадает с контрактом. Ответы приложения этим документом не хранятся.

**Testing**: чтение `AGENTS.md` по сценариям [quickstart.md](./quickstart.md). Приложение для проверки не запускается.

**Target Platform**: репозиторий. Текст открывается как обычный файл и как первый документ, который Cursor и другой агент с `AGENTS.md` видят в корне.

**Project Type**: документация к уже существующему приложению. Код страницы и приёма ответов не меняется.

**Performance Goals**: инженер дочитывает текст не дольше 5 минут и пересказывает продукт, стек и четыре пути (SC-001).

**Constraints**: нет второй копии шагов запуска. Нет Spec Kit, ролей агентов и git. Полный разбор оформления и полный перечень отказов не входят.

**Scale/Scope**: один раздел в `AGENTS.md`. При необходимости — правка одной фразы в `README.md`.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

`.specify/memory/constitution.md` остаётся шаблоном Spec Kit и не ратифицирована. Исполнимых принципов нет, нарушений нет. Ворота пройдены до исследования и повторно после дизайна: контракт по-прежнему один раздел и ссылка на руководство, код приложения не затрагивается.

## Project Structure

### Documentation (this feature)

```text
specs/005-beginner-overview/
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
└── tasks.md             # только /speckit-tasks; после смены читателя список обновить
```

### Source Code (repository root)

```text
AGENTS.md                # раздел «Для новичка» заменяется
README.md                # обратная ссылка уже есть; править только при расхождении с контрактом
frontend/                # источник стека страницы, не правится
backend/                 # источник стека приёма ответов, не правится
docker-compose.yml       # источник запуска, не правится
specs/001-mini-form/spec.md
```

**Structure Decision**: Новый код не добавляется. Продуктовый файл — `AGENTS.md`. README трогаем только если фраза «для новичка» пропала или не ведёт в `AGENTS.md`.

## Complexity Tracking

Нарушений конституции нет. Таблица оправданий не нужна.
