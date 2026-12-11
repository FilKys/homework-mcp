# Implementation Plan: Рост формы при загрузке

**Branch**: `003-form-grow` | **Date**: 2026-10-10 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `/specs/003-form-grow/spec.md`

**Note**: This template is filled in by the `/speckit-plan` command; its definition describes the execution workflow.

## Summary

Пока вопросы не пришли, плита показывает заголовок и одну тонкую отметку ожидания, без полей и без ряда полос высотой с поля. Когда вопросы пришли, отметка уходит и регион формы раскрывается непрерывно. Если загрузка отвергнута, отметка сменяется плашкой «вопросы не загрузились», плита не вырастает до высоты формы. При `prefers-reduced-motion: reduce` смена сразу.

Подход: убрать `LoadingBars` из четырёх полос. Отметка ожидания и форма остаются в уже существующих обёртках CSS grid `0fr`/`1fr`. Длительность раскрытия формы чуть длиннее остальных регионов, чтобы рост был заметен. Контракт HTTP не меняется. Подробности — в [research.md](./research.md).

## Technical Context

**Language/Version**: TypeScript 5.x (фронт). Бэкенд этой фичей не меняется.

**Primary Dependencies**: Vite 6, React 19, существующие стили `frontend/src/styles.css` и компонент `Collapse` в `frontend/src/App.tsx`

**Storage**: N/A. Новых хранимых данных нет.

**Testing**: Vitest и Testing Library в `frontend/src/App.test.tsx`. Рост высоты глазом по [quickstart.md](./quickstart.md) и через пересобранный контейнер фронта на порту 8080.

**Target Platform**: Браузер. Локальный просмотр — Docker Compose, сервис `frontend`.

**Project Type**: web-приложение, правка только фронта

**Performance Goals**: глаз различает промежуточную высоту при росте до формы. Длительность перехода около 0.45s, `ease-out`, только у региона формы.

**Constraints**: одна тонкая отметка, не скелет полей и не крутящийся знак на всю плиту; нет кнопки повтора загрузки; при reduced motion анимации нет; верх плиты не прыгает одним кадром; отклик кнопки «Сохранено» и плашка отказа отправки не меняются

**Scale/Scope**: один экран мини-формы, только состояние до появления формы

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

`.specify/memory/constitution.md` остаётся шаблоном Spec Kit и не ратифицирована. Исполнимых принципов нет, нарушений нет. Ворота пройдены до исследования и повторно после дизайна.

## Project Structure

### Documentation (this feature)

```text
specs/003-form-grow/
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
├── LoadingBars.tsx
└── styles.css
```

**Structure Decision**: Правки только во фронте. `LoadingBars.tsx` удаляется, если после замены на тонкую отметку не остаётся использований. Бэкенд и контракт `specs/001-mini-form/contracts/http-api.md` не трогаем. Состояния кнопки из `specs/002-smooth-feedback` не переписываем.

## Complexity Tracking

Нарушений конституции нет. Таблица не заполняется.
