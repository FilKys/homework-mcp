# Implementation Plan: Структура и границы

**Branch**: `006-structure-boundaries` | **Date**: 2026-12-06 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `/specs/006-structure-boundaries/spec.md`

**Note**: This template is filled in by the `/speckit-plan` command; its definition describes the execution workflow.

## Summary

Отдельный документ в корне для инженера и агента: модули верхнего уровня, ответственность, что не трогать, граница frontend/backend, порядок Spec Kit при смене поведения, правило git. Роли агентов в текст не входят.

Технический подход: не новое поведение приложения. Файл — `ARCHITECTURE.md`. Из раздела «Граница» в [AGENTS.md](../../AGENTS.md) — ссылка на него; тело не копируется. Факты модулей — из уже принятого входа для новичка и из репозитория. Текст этим планом не пишется: его даст `/speckit-implement` после задач.

## Technical Context

**Language/Version**: Markdown на русском.

**Primary Dependencies**: нет новых. Spec Kit в репозитории уже есть; документ ссылается на порядок, не ставит инструментарий.

**Storage**: новый `ARCHITECTURE.md` в корне. Точечная правка раздела «Граница» в `AGENTS.md`.

**Testing**: чтение `ARCHITECTURE.md` и ссылки в `AGENTS.md` по [quickstart.md](./quickstart.md). Приложение не запускается.

**Target Platform**: репозиторий.

**Project Type**: документация. Код `frontend/` и `backend/` не меняется.

**Performance Goals**: чтение документа не дольше 5 минут с пересказом четырёх модулей (SC-001).

**Constraints**: только верхний уровень. Нет ролей агентов. Нет команд запуска. Нет внутренних пакетов.

**Scale/Scope**: один новый файл и правка одного раздела в `AGENTS.md`.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

`.specify/memory/constitution.md` — шаблон, не ратифицирован. Исполнимых принципов нет, нарушений нет. Ворота пройдены до исследования и после дизайна.

## Project Structure

### Documentation (this feature)

```text
specs/006-structure-boundaries/
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
└── tasks.md             # только /speckit-tasks
```

### Source Code (repository root)

```text
ARCHITECTURE.md          # итог, пишется на /speckit-implement
AGENTS.md                # раздел «Граница» — ссылка, без копирования тела
frontend/ backend/ docker-compose.yml specs/   # источники фактов, не правятся
```

**Structure Decision**: Новый код не добавляется. Продуктовые файлы — `ARCHITECTURE.md` и правка ссылки в `AGENTS.md`.

## Complexity Tracking

Нарушений конституции нет. Таблица оправданий не нужна.
