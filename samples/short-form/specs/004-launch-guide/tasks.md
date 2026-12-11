---

description: "Task list for the launch guide"
---

# Tasks: Руководство запуска

**Input**: Design documents from `/specs/004-launch-guide/`

**Prerequisites**: plan.md (required), spec.md (required for user stories), research.md, data-model.md, contracts/

**Tests**: Automated test tasks are not included. Validation is a manual read of `README.md` against `specs/004-launch-guide/quickstart.md`.

**Organization**: Tasks are grouped by user story so each story can be checked on its own. The only product file is `README.md` at the repository root. Do not edit frontend, backend, or `docker-compose.yml`.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: Which user story this task belongs to (e.g., US1, US2, US3)
- Include exact file paths in descriptions

## Path Conventions

- Product file: `README.md` at the repository root
- Fact sources (read only): `docker-compose.yml`, `specs/001-mini-form/quickstart.md`
- Contract and check: `specs/004-launch-guide/contracts/readme.md`, `specs/004-launch-guide/quickstart.md`, `specs/004-launch-guide/data-model.md`

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Confirm the already decided launch facts before any guide text is written

- [X] T001 [P] Confirm in `docker-compose.yml` that the page is published as `8080:80` and the questions API as `8081:8080`, and that the answers-holding service is named `backend`
- [X] T002 [P] Confirm in `specs/001-mini-form/quickstart.md` the single start `docker compose up --build` from the repo root and the single full stop `docker compose down`

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Create the single root guide with the contract section order and nothing else

**⚠️ CRITICAL**: No user story work can begin until this phase is complete

- [X] T003 Create `README.md` at the repository root with exactly these sections in this order and empty bodies: preconditions, start, addresses, liveness checks, stop, memory — matching `specs/004-launch-guide/contracts/readme.md` and `specs/004-launch-guide/data-model.md`

**Checkpoint**: Foundation ready — user story sections can now be filled

---

## Phase 3: User Story 1 - Запустить и открыть страницу (Priority: P1) 🎯 MVP

**Goal**: A first-time reader sees what must be present, runs one start command from the repo root, and opens the page that shows questions

**Independent Test**: Give someone only `README.md` and a machine that already has Docker and Docker Compose with ports 8080 and 8081 free. They start the app and open the page without asking where the command lives.

### Implementation for User Story 1

- [X] T004 [US1] Write the preconditions section in `README.md` with the verbatim constraints from `specs/004-launch-guide/data-model.md`: Docker and Docker Compose; ports 8080 and 8081 free; do not describe installation; if either tool is missing, say launch is impossible and do not offer a workaround
- [X] T005 [US1] Write the start section in `README.md` with exactly one command from the repository root: `docker compose up --build` (constraint in `specs/004-launch-guide/data-model.md`: «Ровно одна команда из корня: `docker compose up --build`»)
- [X] T006 [US1] Write the page address `http://localhost:8080` in the addresses section of `README.md`, and state that a successful open shows the page with questions; if port 8080 or 8081 is busy, say the start is not successful and the reader checks those two ports

**Checkpoint**: User Story 1 is readable on its own — preconditions, one start command, and the page address are in `README.md`

---

## Phase 4: User Story 2 - Убедиться, что приложение отвечает (Priority: P2)

**Goal**: After start, the reader checks two liveness signs: the page shows questions, and the questions list responds

**Independent Test**: With the app up, follow only the two checks in `README.md` and confirm the page and the questions list, without reading styling scenarios.

### Implementation for User Story 2

- [X] T007 [US2] Write the questions-list address `http://localhost:8081/questions` in the addresses section of `README.md` (constraint in `specs/004-launch-guide/data-model.md`: «Страница `http://localhost:8080`. Список вопросов `http://localhost:8081/questions`»)
- [X] T008 [US2] Write the two liveness checks in `README.md` with the verbatim observations from `specs/004-launch-guide/data-model.md`: page `http://localhost:8080` opens and questions are visible; `http://localhost:8081/questions` returns the list of questions, not a refusal

**Checkpoint**: User Stories 1 and 2 are both readable — two liveness checks name the page and the questions list

---

## Phase 5: User Story 3 - Остановить и понять судьбу ответов (Priority: P3)

**Goal**: The reader stops the app with one command and knows accepted answers disappear when the storing part restarts or the stack is fully stopped, while questions remain

**Independent Test**: After answers have been accepted, restart the storing part as the guide says and confirm old submissions cannot be read on this run, new submissions are accepted again, and the questions are unchanged.

### Implementation for User Story 3

- [X] T009 [US3] Write the stop section in `README.md` with exactly one full-stop command: `docker compose down` (constraint in `specs/004-launch-guide/data-model.md`: «Ровно одна команда полного останова: `docker compose down`»); state that after it the page and the questions list stop responding; do not describe a separate already-running mode — the reader stops, then starts again
- [X] T010 [US3] Write the memory section in `README.md` with the verbatim rules from `specs/004-launch-guide/data-model.md`: restart of service `backend` (`docker compose restart backend`) and a full stop erase accepted answers; the question set stays; a browser refresh does not erase answers on the server; there is no saved-answers list

**Checkpoint**: All three stories are in `README.md` and each section can be checked on its own

---

## Phase 6: Polish & Cross-Cutting Concerns

**Purpose**: Confirm the single file matches the contract and the manual quickstart

- [X] T011 Confirm `README.md` contains exactly one start command (`docker compose up --build`) and exactly one full-stop command (`docker compose down`), per `specs/004-launch-guide/quickstart.md` scenario 2
- [X] T012 Confirm `README.md` does not contain slab animation scenarios, button copy from features 002/003, `npm test`, Kotest, `npm run dev` as a launch step, or a second start or stop command, per `specs/004-launch-guide/contracts/readme.md` and `specs/004-launch-guide/quickstart.md` scenario 4
- [X] T013 Walk `README.md` against scenarios 1–5 in `specs/004-launch-guide/quickstart.md` and fix only `README.md` until each scenario is satisfied

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: No dependencies — can start immediately
- **Foundational (Phase 2)**: Depends on Setup completion — BLOCKS all user stories
- **User Stories (Phase 3+)**: All depend on Foundational phase completion
  - Story text is independently testable, but every story writes `README.md`, so fill sections in priority order P1 → P2 → P3
- **Polish (Final Phase)**: Depends on all desired user stories being complete

### User Story Dependencies

- **User Story 1 (P1)**: Can start after Foundational (Phase 2) — no dependency on other stories
- **User Story 2 (P2)**: Can start after Foundational (Phase 2) — adds the questions-list address and the two liveness checks; readable without User Story 3
- **User Story 3 (P3)**: Can start after Foundational (Phase 2) — adds stop and memory; readable without re-checking styling

### Within Each User Story

- Section order inside `README.md` follows `specs/004-launch-guide/contracts/readme.md`: preconditions, start, addresses, liveness, stop, memory
- No automated tests
- Story section complete before moving to the next priority

### Parallel Opportunities

- T001 and T002 touch different source files and can run in parallel
- T003 through T013 all write or check `README.md` and stay sequential

---

## Parallel Example: Setup

```bash
# Confirm launch facts in two source files together:
Task: "Confirm page port 8080:80 and API port 8081:8080 in docker-compose.yml"
Task: "Confirm docker compose up --build and docker compose down in specs/001-mini-form/quickstart.md"
```

---

## Implementation Strategy

### MVP First (User Story 1 Only)

1. Complete Phase 1: Setup
2. Complete Phase 2: Foundational (CRITICAL — blocks all stories)
3. Complete Phase 3: User Story 1
4. **STOP and VALIDATE**: Preconditions, one start command, and `http://localhost:8080` are in `README.md`
5. Demo the start-and-open path if ready

### Incremental Delivery

1. Complete Setup + Foundational → empty `README.md` with the six headings
2. Add User Story 1 → reader can start and open the page (MVP)
3. Add User Story 2 → reader can check both liveness signs
4. Add User Story 3 → reader can stop and knows answers are memory-only
5. Polish → one start, one stop, forbidden topics absent, quickstart scenarios 1–5 pass

### Parallel Team Strategy

With multiple readers of sources:

1. Complete T001 and T002 in parallel
2. Then one person fills `README.md` in story order, because every story edits the same file

---

## Notes

- [P] tasks = different files, no dependencies
- [Story] label maps task to a specific user story
- Each user story is a section of the same `README.md` and is checked by reading that section
- Do not add automated tests, `npm test`, Kotest, or `npm run dev`
- Do not edit `docker-compose.yml`, frontend, or backend
- Commit after each task or logical group
- Stop at any checkpoint to validate that story's section on its own
