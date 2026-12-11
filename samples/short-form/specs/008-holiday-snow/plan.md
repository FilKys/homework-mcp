# Implementation Plan: Новогодний снег на странице

**Branch**: `008-holiday-snow` | **Date**: 2026-12-06 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `/specs/008-holiday-snow/spec.md`

**Note**: This template is filled in by the `/speckit-plan` command; its definition describes the execution workflow.

## Summary

На странице кнопка «Снег выкл» / «Снег вкл». По открытии снег выключен и снежинок нет. Включение пускает мелкие бирюзовые и пурпурные снежинки с верхнего края вниз. Выключение сразу меняет подпись и прекращает вход новых; уже видимые доходят до низа и там исчезают. Повторное включение снова начинает сверху, не сбрасывая тех, кто ещё падает. Просьба уменьшить движение движение гасит. Форма, вопросы и отправка не меняются.

Подход: состояние только в странице, слой элементов со сдвигом вниз, кнопка вне формы. Подробности — в [research.md](./research.md).

## Technical Context

**Language/Version**: TypeScript 5.x (фронт). Бэкенд этой фичей не меняется.

**Primary Dependencies**: Vite 6, React 19, стили `frontend/src/styles.css` (`--cyan` `#19e6ff`, `--magenta` `#ff2bd6`, сцена `.stage`, плита `.slab`)

**Storage**: N/A. Выбор снега не пишется ни в память сервера, ни между открытиями страницы.

**Testing**: Vitest и Testing Library в `frontend/`. Падение, допад и свет — глазом по [quickstart.md](./quickstart.md) на http://localhost:8080.

**Target Platform**: Браузер. Локальный просмотр — Docker Compose, сервис `frontend` на порту 8080.

**Project Type**: web-приложение, правка только фронта

**Performance Goals**: снег не мешает нажать поле и «Отправить» с первой попытки. На экране одновременно около тридцати снежинок, не завеса.

**Constraints**: по умолчанию выключено; новые только сверху; выключение не стирает уже летящих; они доходят до низа; кнопка вне полей и не заменяет «Отправить»; палитра страницы, не белый праздничный слой; при уменьшении движения снежинки не едут, выключение убирает их сразу; рост плиты, плашки и «Сохранено» не меняются

**Scale/Scope**: один экран мини-формы, один переключатель и один слой снега

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

`.specify/memory/constitution.md` остаётся шаблоном Spec Kit и не ратифицирована. Исполнимых принципов нет, нарушений нет. Ворота пройдены до исследования и повторно после дизайна.

## Project Structure

### Documentation (this feature)

```text
specs/008-holiday-snow/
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
├── styles.css
└── Snow.tsx
```

**Structure Decision**: Правки только во фронте. Состояние снега и кнопка живут рядом со сценой в `App.tsx`, вне `<form>`. Появление, путь вниз и снятие у нижнего края — в `Snow.tsx`. Вид кнопки и снежинок — в `styles.css`. Бэкенд, `README.md`, `homework_1/REPORT.md` и контракт `specs/001-mini-form/contracts/http-api.md` не трогаем.

## Complexity Tracking

Нарушений конституции нет. Таблица не заполняется.
