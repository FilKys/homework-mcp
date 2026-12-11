# Implementation Plan: Правила взаимодействия с AI

**Branch**: `007-ai-interaction` | **Date**: 2026-12-06 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `/specs/007-ai-interaction/spec.md`

**Note**: This template is filled in by the `/speckit-plan` command; its definition describes the execution workflow.

## Summary

Отдельный документ в корне для инженера и AI: как ставить задачу, обязательные правила агента, роли research/coder/tester, отсылка к Spec Kit в `ARCHITECTURE.md`, два коротких примера постановки. Полный порядок Spec Kit, список «не трогать» и команды запуска не копируются.

Технический подход: не новое поведение приложения. Файл — `AI.md`. Из [AGENTS.md](../../AGENTS.md) — ссылка; раздел «Граница» обновляется так, что роли больше не «ещё не описаны». Текст этим планом не пишется: его даст `/speckit-implement` после задач.

## Technical Context

**Language/Version**: Markdown на русском.

**Primary Dependencies**: нет новых. Опирается на уже принятые `AGENTS.md` и `ARCHITECTURE.md`.

**Storage**: новый `AI.md` в корне. Точечная правка ссылок в `AGENTS.md`.

**Testing**: чтение `AI.md` и ссылки в `AGENTS.md` по [quickstart.md](./quickstart.md). Приложение не запускается.

**Target Platform**: репозиторий (человек и Cursor/другой агент).

**Project Type**: документация. Код приложения не меняется.

**Performance Goals**: чтение не дольше 5 минут с постановкой из четырёх частей (SC-001).

**Constraints**: нет полной копии Spec Kit; нет полной копии списка «не трогать»; нет команд запуска; нет дубля «Для новичка».

**Scale/Scope**: один новый файл и правка `AGENTS.md`.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

`.specify/memory/constitution.md` — шаблон, не ратифицирован. Нарушений нет. Ворота пройдены до исследования и после дизайна.

## Project Structure

### Documentation (this feature)

```text
specs/007-ai-interaction/
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
└── tasks.md
```

### Source Code (repository root)

```text
AI.md                    # итог
AGENTS.md                # ссылка; правка «Граница»
ARCHITECTURE.md          # только отсылка, не правится этим срезом без нужды
README.md                # не дублируется
```

**Structure Decision**: Новый код не добавляется. Продуктовые файлы — `AI.md` и ссылка в `AGENTS.md`.

## Complexity Tracking

Нарушений конституции нет.
