# Implementation Plan: Руководство запуска

**Branch**: `004-launch-guide` | **Date**: 2026-10-10 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `/specs/004-launch-guide/spec.md`

**Note**: This template is filled in by the `/speckit-plan` command; its definition describes the execution workflow.

## Summary

Один документ в корне репозитория, по которому человек впервые поднимает mini-form, проверяет страницу и список вопросов и останавливает приложение. Он же говорит, что принятые ответы не переживают перезапуск бэка.

Технический подход: не новое поведение приложения. Текст собирается из [specs/001-mini-form/quickstart.md](../001-mini-form/quickstart.md) и [docker-compose.yml](../../docker-compose.yml) и кладётся в `README.md` в корне. Сценарии оформления из 002 и 003 и автотесты в этот документ не входят. Сам текст README этим планом не пишется: его даст `/speckit-implement` после задач.

## Technical Context

**Language/Version**: Markdown. Приложение, которое описывает документ: TypeScript 5.x / Vite на сборке фронта, Kotlin 2.1 / Java 21 / Spring Boot 3.4 на бэке.

**Primary Dependencies**: Docker и Docker Compose на машине читателя. Рантайм страницы — nginx в контейнере, Node только на сборке образа.

**Storage**: документ `README.md` в корне репозитория. Ответы приложения по-прежнему в памяти процесса бэка и этим документом не хранятся.

**Testing**: сверка README со сценариями в [quickstart.md](./quickstart.md). Автотесты приложения в руководство не входят.

**Target Platform**: локальный Docker Compose. Страница `http://localhost:8080`, список вопросов `http://localhost:8081/questions`.

**Project Type**: документация к уже существующему web-приложению. Код фронта и бэка не меняется.

**Performance Goals**: читатель поднимает приложение и открывает страницу менее чем за 10 минут по одному README (SC-001).

**Constraints**: одна команда запуска и одна команда полного останова. Не описывать `npm run dev`, Kotest, Vitest и сценарии плиты. Не обещать просмотр сохранённых ответов.

**Scale/Scope**: один файл README. Источники фактов: quickstart 001 и compose. Порты 8080 и 8081.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

`.specify/memory/constitution.md` остаётся шаблоном Spec Kit и не ратифицирована. Исполнимых принципов нет, нарушений нет. Ворота пройдены до исследования и повторно после дизайна.

## Project Structure

### Documentation (this feature)

```text
specs/004-launch-guide/
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
└── tasks.md             # только /speckit-tasks, этим планом не создаётся
```

### Source Code (repository root)

```text
README.md                # итог, пишется на /speckit-implement
docker-compose.yml       # источник портов и сервисов, не правится
specs/001-mini-form/quickstart.md
```

**Structure Decision**: Новый код не добавляется. Единственный новый файл продукта — `README.md` в корне. Факты не дублируются в quickstart 002 и 003.

## Complexity Tracking

Нарушений конституции нет. Таблица оправданий не нужна.
