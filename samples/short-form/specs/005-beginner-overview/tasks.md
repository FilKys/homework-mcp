---

description: "Task list for the beginner project overview (engineer reader)"
---

# Tasks: Описание проекта для новичка

**Input**: Design documents from `/specs/005-beginner-overview/`

**Prerequisites**: plan.md (required), spec.md (required for user stories), research.md, data-model.md, contracts/

**Tests**: Automated test tasks are not included. Validation is a manual read of `AGENTS.md` and the README link against `specs/005-beginner-overview/quickstart.md`. The application is not started.

**Organization**: Tasks are grouped by user story. The product file is `AGENTS.md` at the repository root (replace the existing beginner section). `README.md` is touched only if the «для новичка» link is missing or wrong. Do not edit frontend, backend, or `docker-compose.yml`.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: Which user story this task belongs to (e.g., US1, US2, US3)
- Include exact file paths in descriptions

## Path Conventions

- Product file: `AGENTS.md` at the repository root, section «Для новичка» only
- Optional one-line link: `README.md` at the repository root, before «Предусловия»
- Fact sources (read only): `specs/001-mini-form/spec.md`, `frontend/package.json`, `backend/build.gradle.kts`, `docker-compose.yml`, `README.md`
- Contract and check: `specs/005-beginner-overview/contracts/beginner.md`, `specs/005-beginner-overview/data-model.md`, `specs/005-beginner-overview/quickstart.md`

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Confirm repository facts and the existing README link before rewriting the beginner section

- [X] T001 [P] Confirm product and answer-fate facts in `specs/001-mini-form/spec.md`: one page; 3–5 questions; free text; no account; no saved-answer view; refresh does not erase accepted answers; restart erases them and keeps questions; at most 100 sends and at most one hour
- [X] T002 [P] Confirm stack and layout facts: TypeScript, React, Vite in `frontend/package.json`; Kotlin, Spring Boot in `backend/build.gradle.kts`; Docker Compose and services in `docker-compose.yml`; paths `frontend/`, `backend/`, `docker-compose.yml`, `specs/`
- [X] T003 [P] Confirm in `README.md` that a sentence before «Предусловия» links «для новичка» to `AGENTS.md` and that launch blocks are present; note whether T011 must edit README

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Replace the beginner section skeleton with the engineer contract part order

**⚠️ CRITICAL**: No user story work can begin until this phase is complete

- [X] T004 Replace the section «Для новичка» in `AGENTS.md` so it has exactly these empty parts in this order and no other sections: «Что это», «Стек», «Где лежит», «Запуск», «Как проверить», «Судьба ответов», «Граница» — matching `specs/005-beginner-overview/contracts/beginner.md` and `specs/005-beginner-overview/data-model.md`

**Checkpoint**: Foundation ready — user story parts can now be filled

---

## Phase 3: User Story 1 - Понять продукт и стек (Priority: P1) 🎯 MVP

**Goal**: An engineer new to the repo can retell the product, name the stack, and name the four paths

**Independent Test**: Give someone only `AGENTS.md`. They retell purpose, stack, and paths without opening code.

### Implementation for User Story 1

- [X] T005 [US1] Write the «Что это» part in `AGENTS.md` in plain Russian with the verbatim constraints from `specs/005-beginner-overview/data-model.md`: «Одна страница. Один и тот же набор из 3–5 вопросов. Ответ — свободный текст. Учётной записи нет.»
- [X] T006 [US1] Write the «Стек» part in `AGENTS.md` with the verbatim constraints from `specs/005-beginner-overview/data-model.md`: «Страница: TypeScript, React, Vite. Приём ответов: Kotlin, Spring Boot. Запуск: Docker Compose.»
- [X] T007 [US1] Write the «Где лежит» part in `AGENTS.md` naming exactly `frontend/`, `backend/`, `docker-compose.yml`, `specs/` per `specs/005-beginner-overview/data-model.md`

**Checkpoint**: User Story 1 is readable on its own — product, stack, and paths are in `AGENTS.md`

---

## Phase 4: User Story 2 - Знать запуск, проверку и судьбу ответов (Priority: P2)

**Goal**: The engineer finds the launch guide, knows two liveness signs, and knows what happens to answers

**Independent Test**: From `AGENTS.md` alone, point to the launch guide, name both liveness signs, and correctly answer refresh vs restart and the storage limits.

### Implementation for User Story 2

- [X] T008 [US2] Write the «Запуск» part in `AGENTS.md` as one phrase whose visible words are «руководство запуска» and whose link target is `README.md`; no commands (constraint in `specs/005-beginner-overview/data-model.md`: «Одна фраза со ссылкой на руководство запуска (`README.md`). Шагов и команд нет.»)
- [X] T009 [US2] Write the «Как проверить» part in `AGENTS.md` with the verbatim constraints from `specs/005-beginner-overview/data-model.md`: «Страница показывает вопросы. Список вопросов отвечает.»
- [X] T010 [US2] Write the «Судьба ответов» part in `AGENTS.md` with the verbatim constraints from `specs/005-beginner-overview/data-model.md`: «Просмотра нет. Обновление страницы принятые ответы не стирает. Перезапуск стирает, вопросы остаются. Не больше 100 отправок и не дольше одного часа; лишние с самых старых; новая остаётся.»
- [X] T011 [US2] If and only if T003 found the README link missing or wrong, insert or fix one sentence in `README.md` before «Предусловия» with visible words «для новичка» and target `AGENTS.md`; otherwise leave `README.md` unchanged

**Checkpoint**: User Stories 1 and 2 are both readable — launch pointer, liveness, and answer fate do not require opening code

---

## Phase 5: User Story 3 - Не ждать в этом тексте порядок правок (Priority: P3)

**Goal**: The engineer sees that Spec Kit, agent roles, and git are outside this section

**Independent Test**: From `AGENTS.md`, the reader finds no Spec Kit steps, agent roles, or git rules and sees that change order is documented separately.

### Implementation for User Story 3

- [X] T012 [US3] Write the «Граница» part in `AGENTS.md` stating that the change order, agent roles, and git are not described here and belong to a separate instructions layer, per `specs/005-beginner-overview/contracts/beginner.md` and `specs/005-beginner-overview/data-model.md`

**Checkpoint**: All three stories are in place. The section stays a quick engineer entry, not a full playbook

---

## Phase 6: Polish & Cross-Cutting Concerns

**Purpose**: Confirm the beginner section matches the contract and the manual quickstart

- [X] T013 Confirm `AGENTS.md` has only the section «Для новичка» and does not contain launch commands, a second copy of README steps, Spec Kit steps, agent roles, or git rules, per `specs/005-beginner-overview/contracts/beginner.md`
- [X] T014 Walk `AGENTS.md` and the README «для новичка» sentence against scenarios 1–4 in `specs/005-beginner-overview/quickstart.md` and fix only those files until each scenario is satisfied. Do not start the application

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: No dependencies — can start immediately
- **Foundational (Phase 2)**: Depends on Setup — BLOCKS all user stories
- **User Stories (Phase 3+)**: All depend on Foundational; fill `AGENTS.md` in priority order P1 → P2 → P3
- **Polish (Final Phase)**: Depends on all desired user stories being complete

### User Story Dependencies

- **User Story 1 (P1)**: After Foundational — no dependency on other stories
- **User Story 2 (P2)**: After Foundational — adds launch, liveness, answer fate; T011 may edit README
- **User Story 3 (P3)**: After Foundational — adds the boundary note

### Within Each User Story

- Part order inside `AGENTS.md` follows `specs/005-beginner-overview/contracts/beginner.md`
- No automated tests
- Story part complete before moving to the next priority

### Parallel Opportunities

- T001, T002, and T003 read different files and can run in parallel
- T005–T010, T012–T014 all write or check `AGENTS.md` and stay sequential
- T011 edits `README.md` and can run beside T008–T010 only when T003 already decided an edit is required

---

## Parallel Example: Setup

```bash
# Confirm facts in three source areas together:
Task: "Confirm product facts in specs/001-mini-form/spec.md"
Task: "Confirm stack in frontend/package.json and backend/build.gradle.kts"
Task: "Confirm the для новичка link in README.md"
```

---

## Implementation Strategy

### MVP First (User Story 1 Only)

1. Complete Phase 1: Setup
2. Complete Phase 2: Foundational
3. Complete Phase 3: User Story 1
4. **STOP and VALIDATE**: product, stack, and paths are in `AGENTS.md`
5. Demo the retelling if ready

### Incremental Delivery

1. Setup + Foundational → empty engineer skeleton in `AGENTS.md`
2. User Story 1 → product and stack (MVP)
3. User Story 2 → launch pointer, liveness, answer fate
4. User Story 3 → boundary note
5. Polish → quickstart scenarios 1–4 pass, application not started

### Parallel Team Strategy

1. Complete T001–T003 in parallel
2. Then one person fills `AGENTS.md` in story order
3. T011 runs only if README needs a fix

---

## Notes

- [P] tasks = different files, no dependencies
- [Story] label maps task to a specific user story
- Replace the previous non-engineer beginner text; do not leave both audiences in one file
- Do not add automated tests and do not start the application for this check
- Do not edit frontend, backend, or `docker-compose.yml`
- Do not commit unless the user asks
- Stop at any checkpoint to validate that story's part on its own
