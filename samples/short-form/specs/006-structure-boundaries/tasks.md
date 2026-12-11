---

description: "Task list for structure and boundaries documentation"
---

# Tasks: Структура и границы

**Input**: Design documents from `/specs/006-structure-boundaries/`

**Prerequisites**: plan.md (required), spec.md (required for user stories), research.md, data-model.md, contracts/

**Tests**: Automated test tasks are not included. Validation is a manual read of `ARCHITECTURE.md` and the «Граница» link in `AGENTS.md` against `specs/006-structure-boundaries/quickstart.md`. The application is not started.

**Organization**: Tasks are grouped by user story. Product files: new `ARCHITECTURE.md` at the repository root; point edit of «Граница» in `AGENTS.md`. Do not edit frontend, backend, or `docker-compose.yml`.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: Which user story this task belongs to (e.g., US1, US2, US3)
- Include exact file paths in descriptions

## Path Conventions

- Product file: `ARCHITECTURE.md` at the repository root
- Link: `AGENTS.md` section «Граница»
- Fact sources (read only): `AGENTS.md` (beginner section), `frontend/`, `backend/`, `docker-compose.yml`, `specs/`, `.cursor/rules/session-report.mdc`
- Contract and check: `specs/006-structure-boundaries/contracts/architecture.md`, `specs/006-structure-boundaries/data-model.md`, `specs/006-structure-boundaries/quickstart.md`

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Confirm module facts and the current «Граница» text before writing the document

- [X] T001 [P] Confirm top-level layout and responsibilities against the repo and `AGENTS.md`: `frontend/` is the visitor page; `backend/` accepts and stores answers in memory; `docker-compose.yml` runs both services; `specs/` holds behaviour specs, not app runtime code
- [X] T002 [P] Confirm do-not-rewrite targets exist or are named as decided: `homework_1/REPORT.md`, `frontend/dist`, `frontend/node_modules`, and that `homework_1/REPORT.md` is session-journal territory per `.cursor/rules/session-report.mdc`
- [X] T003 [P] Read the current «Граница» section in `AGENTS.md` and note the exact sentences to replace with a link to `ARCHITECTURE.md` while keeping agent roles marked as not described in this slice

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Create the empty document with the contract part order

**⚠️ CRITICAL**: No user story work can begin until this phase is complete

- [X] T004 Create `ARCHITECTURE.md` at the repository root with exactly these empty parts in this order: «Модули», «Не трогать», «Граница правок», «Spec Kit», «Git», «Вне этого файла» — matching `specs/006-structure-boundaries/contracts/architecture.md` and `specs/006-structure-boundaries/data-model.md`

**Checkpoint**: Foundation ready — user story parts can now be filled

---

## Phase 3: User Story 1 - Увидеть модули и ответственность (Priority: P1) 🎯 MVP

**Goal**: A reader can name the four top-level parts and what each is responsible for

**Independent Test**: Give someone only `ARCHITECTURE.md`. They name four parts and each responsibility without opening code.

### Implementation for User Story 1

- [X] T005 [US1] Write the «Модули» part in `ARCHITECTURE.md` in plain Russian covering `frontend/`, `backend/`, `docker-compose.yml`, and `specs/` with the responsibility and non-responsibility rules from `specs/006-structure-boundaries/research.md` and `specs/006-structure-boundaries/data-model.md`

**Checkpoint**: User Story 1 is readable on its own

---

## Phase 4: User Story 2 - Знать ограничения на изменения (Priority: P2)

**Goal**: The reader knows do-not-rewrite files, frontend/backend ownership, and Spec Kit before code

**Independent Test**: From `ARCHITECTURE.md` alone, correctly answer questions about `homework_1/REPORT.md`/`dist`/`node_modules`, page-only edits, and behaviour change order.

### Implementation for User Story 2

- [X] T006 [US2] Write the «Не трогать» part in `ARCHITECTURE.md` with the verbatim constraint from `specs/006-structure-boundaries/data-model.md`: do not rewrite entirely `homework_1/REPORT.md`, `frontend/dist`, `frontend/node_modules`
- [X] T007 [US2] Write the «Граница правок» part in `ARCHITECTURE.md` with the verbatim constraints from `specs/006-structure-boundaries/data-model.md`: page → only `frontend/`; accept/store answers → only `backend/`; both together only with an explicit reason in the task
- [X] T008 [US2] Write the «Spec Kit» part in `ARCHITECTURE.md` with the verbatim constraints from `specs/006-structure-boundaries/data-model.md`: behaviour change is spec → confirmation → plan → confirmation → tasks → code; a request to describe stays a document

**Checkpoint**: User Stories 1 and 2 are both readable

---

## Phase 5: User Story 3 - Знать правило git и найти документ из AGENTS (Priority: P3)

**Goal**: Git rule is in the document; `AGENTS.md` links to it; agent roles are absent

**Independent Test**: From updated `AGENTS.md` open `ARCHITECTURE.md`. Find the git rule. Find no research/coder/tester roles.

### Implementation for User Story 3

- [X] T009 [P] [US3] Write the «Git» part in `ARCHITECTURE.md` stating commit and push only on an explicit human request, per `specs/006-structure-boundaries/data-model.md`
- [X] T010 [P] [US3] Write the «Вне этого файла» part in `ARCHITECTURE.md` stating that research/coder/tester roles are not described here, per `specs/006-structure-boundaries/contracts/architecture.md`
- [X] T011 [P] [US3] Update the «Граница» section in `AGENTS.md` so it links to `ARCHITECTURE.md` for structure and change boundaries and does not paste the body of that file; keep agent roles marked as not described in this slice, per T003 notes and `specs/006-structure-boundaries/data-model.md`

**Checkpoint**: Link from `AGENTS.md` works; git rule present; roles absent

---

## Phase 6: Polish & Cross-Cutting Concerns

**Purpose**: Confirm the document matches the contract and the manual quickstart

- [X] T012 Confirm `ARCHITECTURE.md` has no launch commands, no inner frontend/backend packages, no research/coder/tester role playbooks, and no second copy of the beginner section, per `specs/006-structure-boundaries/contracts/architecture.md`
- [X] T013 Walk `ARCHITECTURE.md` and the «Граница» link in `AGENTS.md` against scenarios 1–4 in `specs/006-structure-boundaries/quickstart.md` and fix only those files until each scenario is satisfied. Do not start the application

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: No dependencies
- **Foundational (Phase 2)**: Depends on Setup — BLOCKS all user stories
- **User Stories (Phase 3+)**: Depend on Foundational; fill in priority order P1 → P2 → P3
- **Polish**: Depends on all desired user stories

### User Story Dependencies

- **User Story 1 (P1)**: After Foundational
- **User Story 2 (P2)**: After Foundational
- **User Story 3 (P3)**: After Foundational; T009/T010 write `ARCHITECTURE.md`, T011 writes `AGENTS.md`

### Parallel Opportunities

- T001–T003 in parallel
- T009, T010, and T011 can run in parallel after T008 (T011 is a different file)
- T005–T008 sequential in the same file

---

## Parallel Example: Setup and User Story 3

```bash
# Confirm facts together:
Task: "Confirm module responsibilities"
Task: "Confirm do-not-rewrite targets"
Task: "Read current Граница in AGENTS.md"

# After Spec Kit part exists:
Task: "Write Git part in ARCHITECTURE.md"
Task: "Write Вне этого файла in ARCHITECTURE.md"
Task: "Update Граница link in AGENTS.md"
```

---

## Implementation Strategy

### MVP First (User Story 1 Only)

1. Setup + Foundational
2. User Story 1 (modules)
3. **STOP and VALIDATE**

### Incremental Delivery

1. Empty `ARCHITECTURE.md` skeleton
2. Modules (MVP)
3. Do-not-touch, ownership, Spec Kit
4. Git + AGENTS link + out-of-scope note
5. Polish against quickstart

---

## Notes

- Do not edit frontend, backend, or `docker-compose.yml`
- Do not commit unless the user asks
- Do not start the application for this check
- Do not invent agent-role playbooks in this slice
