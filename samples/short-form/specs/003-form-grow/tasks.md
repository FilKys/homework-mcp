# Tasks: Рост формы при загрузке

**Input**: Design documents from `/specs/003-form-grow/`

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/ui-states.md, quickstart.md

**Tests**: Существующий `frontend/src/App.test.tsx` проверяет четыре полосы загрузки. Его нужно переписать под одну отметку ожидания, иначе сборка тестов красная. Покадровую плавность тест не доказывает.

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

- [x] T001 Проверить, что `frontend/package.json` уже содержит скрипты `build` и `test` и новых пакетов для фичи не добавлять

---

## Phase 2: Foundational

**Purpose**: Состояние до формы уже есть в `App`. Новых полей не вводить

- [x] T002 Убедиться, что `frontend/src/App.tsx` по-прежнему отличает ожидание (`questions === null` и не `loadFailed`), форму (`questions !== null`) и отказ загрузки (`loadFailed`) и не добавляет новых полей состояния

**Checkpoint**: Три состояния плиты уже выражены, истории меняют только вид ожидания и длительность роста

---

## Phase 3: User Story 1 — Форма вырастает из компактной плиты (Priority: P1)

**Goal**: Пока вопросы не пришли, одна тонкая отметка ожидания. Когда пришли, отметка уходит и регион формы раскрывается.

**Independent Test**: Пока `GET /questions` висит, на плите статус «Загрузка вопросов» и нет полей. После ответа поля есть, статуса нет.

### Implementation for User Story 1

- [x] T003 [US1] В `frontend/src/App.tsx` заменить `LoadingBars` на одну отметку ожидания внутри уже открытого `Collapse`: элемент `role="status"` с именем «Загрузка вопросов», класс тонкой полосы, без четырёх блоков
- [x] T004 [P] [US1] В `frontend/src/styles.css` заменить `.loading-bars` / `.loading-bar` высотой 46px на одну тонкую полосу с бликом. Регион формы (`.collapse-pad`) переводит `grid-template-rows` за 0.45s `ease-out`. Остальные `.collapse` остаются на 0.35s `ease`
- [x] T005 [US1] Удалить `frontend/src/LoadingBars.tsx`, когда на него не останется импортов

### Tests for User Story 1

- [x] T006 [US1] В `frontend/src/App.test.tsx` заменить проверку четырёх `.loading-bar` на одну отметку «Загрузка вопросов» без полей, пока запрос висит, и на отсутствие этой отметки после появления полей

**Checkpoint**: История 1 видна в тесте: одна отметка, затем поля

---

## Phase 4: User Story 2 — Отказ загрузки не раздувает плиту (Priority: P2)

**Goal**: При отказе загрузки отметка уходит, плашка «вопросы не загрузились» раскрывается, форма остаётся закрытой.

**Independent Test**: Неудачный `GET /questions` показывает плашку отказа, без полей и без отметки ожидания.

### Implementation for User Story 2

- [x] T007 [US2] В `frontend/src/App.tsx` оставить плашку «вопросы не загрузились» в своём `Collapse` и не открывать регион формы, пока `questions === null`

### Tests for User Story 2

- [x] T008 [US2] В `frontend/src/App.test.tsx` проверить, что при отказе загрузки виден текст «вопросы не загрузились», нет полей и нет статуса «Загрузка вопросов»

**Checkpoint**: Отказ не показывает форму

---

## Phase 5: User Story 3 — Меньше движения (Priority: P3)

**Goal**: При `prefers-reduced-motion: reduce` блик отметки и переход высоты выключены. Смысл экрана тот же.

**Independent Test**: В стилях reduced motion нет `animation` и `transition` у отметки и у `.collapse`.

### Implementation for User Story 3

- [x] T009 [US3] В `frontend/src/styles.css` в `@media (prefers-reduced-motion: reduce)` заменить `.loading-bar` на класс тонкой отметки и оставить `transition: none` у `.collapse`

**Checkpoint**: Уменьшение движения покрывает новую отметку

---

## Phase 6: Polish

**Purpose**: Сборка и сценарий проверки

- [x] T010 Собрать фронт командой `npm run build` в `frontend`
- [x] T011 Прогнать `npm test` в `frontend`
- [x] T012 Сверить экран с `specs/003-form-grow/quickstart.md`: компактное ожидание, рост до формы, отказ без полей

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: сразу
- **Foundational (Phase 2)**: после Setup, блокирует истории
- **User Stories**: после Phase 2, по порядку P1 → P2 → P3. US2 и US3 трогают те же файлы, что US1, поэтому параллельно их не запускать
- **Polish**: после всех историй

### User Story Dependencies

- **User Story 1 (P1)**: после Phase 2
- **User Story 2 (P2)**: после US1, потому что отметка ожидания уже заменена
- **User Story 3 (P3)**: после US1, потому что класс отметки задаётся там

### Parallel Opportunities

- T004 можно писать рядом с T003, пока оба не сошлись на имени класса отметки. После согласования имени класса T005 зависит от T003

### Parallel Example: User Story 1

```bash
# Разные файлы, одно имя класса согласовать до удаления LoadingBars:
Task: "T003 отметка ожидания в frontend/src/App.tsx"
Task: "T004 стили тонкой полосы и 0.45s в frontend/src/styles.css"
```

---

## Implementation Strategy

### MVP First (User Story 1 Only)

1. Phase 1 и Phase 2
2. Phase 3: одна отметка и рост формы
3. Проверить T006
4. Затем отказ загрузки и reduced motion

### Incremental Delivery

1. US1 — компактное ожидание и рост
2. US2 — отказ не открывает форму
3. US3 — блик и переход выключены при уменьшении движения
4. Polish — build, test, quickstart

---

## Notes

- [P] только у T004: другой файл, чем T003
- Покадровый рост смотрят по quickstart, не в Vitest
- Коммит только по просьбе пользователя
