# Implementation Plan: Mini-form

**Branch**: `001-mini-form` | **Date**: 2026-10-10 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `/specs/001-mini-form/spec.md`

**Note**: This template is filled in by the `/speckit-plan` command; its definition describes the execution workflow.

## Summary

Одна страница со свободными ответами на фиксированный набор из 3–5 вопросов. Успешные отправки дописываются в память процесса: не больше 100 и не старше часа, рестарт очищает список. Неверные отправки отклоняются и не сохраняются. Список сохранённых ответов наружу не отдаётся.

Технический подход: браузер грузит статику React с nginx и сам вызывает Kotlin Spring. Сборка фронта идёт на Node (Vite). В рантайме контейнера фронта Node нет.

Оформление той же страницы: слои фона (тьма, горизонт, сетка, сканлайны) и одна стеклянная плита в CSS, без набора компонентов. Состояния загрузки, формы, успеха и отказа живут на этой плите. Подробности — в [research.md](./research.md), раздел Page look.

## Technical Context

**Language/Version**: TypeScript 5.x (фронт), Kotlin 2.1 / Java 21 (бэк)

**Primary Dependencies**: Vite 6, React 19, nginx (отдача статики); Spring Boot 3.4 WebMVC

**Storage**: список отправок в памяти процесса Spring. При записи вытеснение старше часа и сверх 100. Базы данных нет.

**Testing**: Kotest на бэке, Vitest на фронте. Проверка страницы вручную по [quickstart.md](./quickstart.md). Тестовый код в этот шаг не входит.

**Target Platform**: Linux-контейнеры, локальный запуск через Docker Compose. Браузер на машине разработчика.

**Project Type**: web-приложение, фронт и бэк раздельно

**Performance Goals**: список вопросов виден менее чем за 3 секунды после открытия страницы на локальном compose; после 101-й отправки в памяти 100 последних

**Constraints**: два HTTP-контракта; CORS только для origin фронта; данные пропадают при рестарте бэка; авторизации нет

**Scale/Scope**: один экран, 3–5 вопросов, один локальный пользователь за раз. Нагрузка не цель.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

`.specify/memory/constitution.md` остаётся шаблоном Spec Kit и не ратифицирована. Исполнимых принципов нет, нарушений нет. Ворота пройдены до исследования и повторно после дизайна.

## Project Structure

### Documentation (this feature)

```text
specs/001-mini-form/
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
└── tasks.md             # только /speckit-tasks, этим планом не создаётся
```

### Source Code (repository root)

```text
backend/
├── src/main/kotlin/     # приём ответов, память, CORS
├── src/main/resources/questions.json
└── src/test/kotlin/

frontend/
├── src/                 # одна страница формы
├── nginx.conf
└── Dockerfile

docker-compose.yml
```

**Structure Decision**: Два каталога и compose в корне. Фронт собирается Vite в статику и публикуется nginx на порту 8080. Бэк слушает 8081. Браузер ходит на бэк напрямую, без прокси.

## Complexity Tracking

Нарушений конституции нет. Таблица оправданий не нужна.
