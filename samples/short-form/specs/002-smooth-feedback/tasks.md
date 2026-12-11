# Tasks: Плавный отклик плиты

**Input**: Design documents from `/specs/002-smooth-feedback/`

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/ui-states.md, quickstart.md

**Tests**: Unit-тесты в `frontend/src/App.test.tsx` пишет tester после зелёной сборки боевого кода. В этой сессии тесты не идут раньше реализации.

**Organization**: Задачи сгруппированы по пользовательским историям.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Можно параллельно (разные файлы, нет зависимости от незакрытых задач)
- **[Story]**: US1, US2, US3
- В описании указан путь файла

## Path Conventions

- Фронт: `frontend/src/`
- Бэкенд этой фичей не меняется

## Phase 1: Setup

**Purpose**: Убедиться, что стек фронта уже есть и новых зависимостей не нужно

- [x] T001 Проверить, что `frontend/package.json` уже содержит скрипты `build` и `test` (Vite, React, Vitest) и новых пакетов для фичи не добавлять

---

## Phase 2: Foundational

**Purpose**: Общее состояние экрана из data-model.md, без которого истории не собираются

- [x] T002 Зафиксировать в `frontend/src/App.tsx` поля состояния: `questions` (null, пока вопросы не пришли), `loadFailed`, `values`, `submitting`, `saved` (принятая отправка, поля с тех пор не менялись), `banner` (null или отказ «отправка не принята»)

**Checkpoint**: Состояние плиты выражено в `App`, истории можно делать

---

## Phase 3: User Story 1 — Увидеть, что ответы приняты (Priority: P1)

**Goal**: После успеха кнопка зелёная «Сохранено» и не нажимается, пока человек не изменит хотя бы одно поле. Плашки успеха нет. Отказ — плашка «отправка не принята».

**Independent Test**: Успешная отправка, кнопка не активируется, правка одного поля возвращает «Отправить».

### Implementation for User Story 1

- [x] T003 [US1] В `frontend/src/SubmitButton.tsx` при `saved` и не `busy` показать «Сохранено», класс зелёной кнопки и `disabled`, чтобы её нельзя было активировать указателем и с клавиатуры. Пока `busy`, подпись «Отправить» и кнопка не нажимается
- [x] T004 [US1] В `frontend/src/App.tsx` ставить `saved` только после принятой отправки, сбрасывать `saved` и `banner` в начале запроса, при отказе оставлять текст полей и ставить баннер «отправка не принята», успех без баннера. Любой `onChange`, включая строку из пробелов, сбрасывает `saved` и не возвращает его, если текст снова стал прежним
- [x] T005 [P] [US1] В `frontend/src/styles.css` оставить зелёный вид `.submit-saved` и приглушение `.submit-muted` / `:disabled`, не меняя ширину кнопки

### Tests for User Story 1

- [x] T006 [US1] В `frontend/src/App.test.tsx` проверить: после 201 кнопка «Сохранено» disabled и плашки успеха нет; без правки повторный submit не уходит; правка одного поля, в том числе пробелом, возвращает «Отправить»; отказ показывает «отправка не принята» и оставляет текст

**Checkpoint**: История 1 проверяется тестом без анимации

---

## Phase 4: User Story 2 — Не терять место из-за резких смен (Priority: P2)

**Goal**: Смены полос, плашки загрузки, плашки отказа и подписи кнопки непрерывны. Верх плиты и поля не прыгают одним кадром.

**Independent Test**: На записи или глазом каждая смена из FR-006 показывает промежуточное состояние.

### Implementation for User Story 2

- [x] T007 [US2] В `frontend/src/App.tsx` обернуть полосы загрузки, плашку «вопросы не загрузились» и плашку отказа так, чтобы их появление и исчезновение шли через CSS grid `0fr`/`1fr`, без заранее пустого места под плашку
- [x] T008 [US2] В `frontend/src/styles.css` задать переход `grid-template-rows` и `overflow: hidden` / `min-height: 0` у схлопываемых регионов, переход цвета и тени `.submit`. Плита остаётся по центру, высота меняется непрерывно

### Tests for User Story 2

- [x] T009 [US2] В `frontend/src/App.test.tsx` проверить наличие классов перехода у региона плашки отказа и у кнопки. Покадровую плавность тест не доказывает: её смотрят по `specs/002-smooth-feedback/quickstart.md`

**Checkpoint**: Высота регионов интерполируется стилями

---

## Phase 5: User Story 3 — Уменьшить движение (Priority: P3)

**Goal**: При `prefers-reduced-motion: reduce` те же смены сразу, «Сохранено» по-прежнему не нажимается.

**Independent Test**: С включённым уменьшением движения успех, отказ и загрузка без анимации, тексты те же.

### Implementation for User Story 3

- [x] T010 [US3] В `frontend/src/styles.css` внутри `@media (prefers-reduced-motion: reduce)` обнулить `transition` и `animation` у плиты, полос, баннера, полей, кнопки и регионов grid

### Tests for User Story 3

- [x] T011 [US3] В `frontend/src/App.test.tsx` оставить поведение «Сохранено» независимым от анимации. Отключение transition проверяется присутствием правила reduced motion в `frontend/src/styles.css`, не эмуляцией кадров

**Checkpoint**: Все три истории закрыты в коде

---

## Phase 6: Polish

**Purpose**: Сборка и просмотр

- [x] T012 Собрать фронт: `npm run build` в `frontend`
- [x] T013 Прогнать `npm test` в `frontend`
- [x] T014 Пересобрать контейнер: `docker compose up -d --build frontend` и открыть `http://localhost:8080` по сценариям `specs/002-smooth-feedback/quickstart.md`

---

## Dependencies & Execution Order

### Phase Dependencies

- Setup не блокирует код: стек уже есть
- Foundational T002 блокирует истории
- US2 опирается на разметку `App.tsx` из US1, поэтому после T004
- US3 правит тот же `styles.css`, что T008, поэтому после T008
- Тесты T006, T009, T011 — один файл `App.test.tsx`, строго после зелёной сборки T012 боевого кода, одним проходом tester
- Polish T013 после тестов, T014 после зелёных тестов

### User Story Dependencies

- US1 после T002
- US2 после T004 и T005
- US3 после T008

### Parallel Opportunities

- T003 (`SubmitButton.tsx`) и T005 (`styles.css`, только цвет кнопки) можно параллельно до общей правки `styles.css` в T008
- T007 и T008 последовательно: оба про сетку, T008 после разметки T007
- Тестовые задачи не параллелить: один файл

## Parallel Example: User Story 1

```text
T003 frontend/src/SubmitButton.tsx
T005 frontend/src/styles.css (зелёный .submit-saved)
затем T004 frontend/src/App.tsx
```

## Implementation Strategy

MVP — история 1: кнопка «Сохранено» до первой правки и отказ без плашки успеха. Затем непрерывная высота (US2) и reduced motion (US3). Тесты одним проходом после сборки. Просмотр — контейнер на порту 8080.

## Notes

- Новых пакетов нет
- HTTP-контракт мини-формы не менять
- Коммит только по отдельной просьбе
