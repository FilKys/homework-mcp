# Implementation Plan: Плавный отклик плиты

**Branch**: `002-smooth-feedback` | **Date**: 2026-10-10 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `/specs/002-smooth-feedback/spec.md`

**Note**: This template is filled in by the `/speckit-plan` command; its definition describes the execution workflow.

## Summary

После успешной отправки кнопка становится зелёной «Сохранено» и не нажимается, пока человек не изменит текст хотя бы в одном поле. Плашка успеха не показывается. Отказ остаётся магента-плашкой «отправка не принята». Смены загрузки, плашки отказа и подписи кнопки идут непрерывно; верх плиты и поля не прыгают одним кадром. При `prefers-reduced-motion: reduce` те же смены сразу.

Подход: состояние кнопки и сброс «Сохранено» первой правкой живут в React на уже существующих `App` и `SubmitButton`. Непрерывность высоты — CSS grid (`0fr`/`1fr`) на регионах, которые появляются и исчезают, плюс переход цвета кнопки. Контракт HTTP не меняется. Подробности — в [research.md](./research.md).

## Technical Context

**Language/Version**: TypeScript 5.x (фронт). Бэкенд этой фичей не меняется.

**Primary Dependencies**: Vite 6, React 19, существующие стили `frontend/src/styles.css`

**Storage**: N/A. Новых хранимых данных нет.

**Testing**: Vitest и Testing Library в `frontend/src/App.test.tsx`. Плавность высоты глазом по [quickstart.md](./quickstart.md) и через пересобранный контейнер фронта на порту 8080.

**Target Platform**: Браузер. Локальный просмотр — Docker Compose, сервис `frontend`.

**Project Type**: web-приложение, правка только фронта

**Performance Goals**: глаз различает промежуточное состояние смены из FR-006. Длительность перехода не задана спекой.

**Constraints**: не резервировать пустое место под плашку отказа; не анимировать появление вопросов по одному; не вводить кнопку повтора загрузки; при reduced motion анимации нет; ширина плиты и место кнопки не прыгают из-за смены подписи

**Scale/Scope**: один экран мини-формы

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

`.specify/memory/constitution.md` остаётся шаблоном Spec Kit и не ратифицирована. Исполнимых принципов нет, нарушений нет. Ворота пройдены до исследования и повторно после дизайна.

## Project Structure

### Documentation (this feature)

```text
specs/002-smooth-feedback/
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   └── ui-states.md
└── tasks.md
```

### Source Code (repository root)

```text
frontend/src/
├── App.tsx
├── App.test.tsx
├── SubmitButton.tsx
├── Banner.tsx
├── LoadingBars.tsx
└── styles.css
```

**Structure Decision**: Правки только во фронте. Бэкенд, контракт `specs/001-mini-form/contracts/http-api.md` и хранение ответов не трогаем.

## Complexity Tracking

Нарушений конституции нет. Таблица не заполняется.
