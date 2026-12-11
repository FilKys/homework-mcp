---

description: "Task list for AI interaction rules documentation"
---

# Tasks: Правила взаимодействия с AI

**Input**: Design documents from `/specs/007-ai-interaction/`

**Prerequisites**: plan.md (required), spec.md (required for user stories), research.md, data-model.md, contracts/

**Tests**: Automated tests are not included. Validation is a manual read of `AI.md` and the link in `AGENTS.md` against `specs/007-ai-interaction/quickstart.md`. The application is not started.

**Organization**: Product files: new `AI.md` at the repository root; point edit of «Граница» in `AGENTS.md`. Do not edit frontend, backend, or `docker-compose.yml`. Do not rewrite `ARCHITECTURE.md` body unless a broken relative link must be fixed (prefer not to).

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: Which user story this task belongs to
- Include exact file paths in descriptions

## Path Conventions

- Product file: `AI.md` at the repository root
- Link: `AGENTS.md` section «Граница»
- Pointers (read only): `ARCHITECTURE.md`, `AGENTS.md` beginner section, `README.md`
- Contract and check: `specs/007-ai-interaction/contracts/ai.md`, `data-model.md`, `quickstart.md`, `research.md`

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Confirm existing docs to point at and the current «Граница» wording

- [X] T001 [P] Confirm `ARCHITECTURE.md` already holds Spec Kit order, do-not-rewrite paths, and module ownership so `AI.md` can link instead of copying
- [X] T002 [P] Confirm `AGENTS.md` beginner section and `README.md` exist so `AI.md` can avoid duplicating them
- [X] T003 [P] Read current «Граница» in `AGENTS.md` and note the sentences that still say agent roles are not described; plan the replacement that links both `ARCHITECTURE.md` and `AI.md`

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Create the empty `AI.md` with the contract part order

**⚠️ CRITICAL**: No user story work until this phase is complete

- [X] T004 Create `AI.md` at the repository root with exactly these empty parts in this order: «Постановка задачи», «Примеры», «Обязательные правила», «Роли» — matching `specs/007-ai-interaction/contracts/ai.md` and `specs/007-ai-interaction/data-model.md`

**Checkpoint**: Skeleton ready

---

## Phase 3: User Story 1 - Поставить задачу (Priority: P1) 🎯 MVP

**Goal**: Engineer sees the four-part task template and one good / one bad example

**Independent Test**: From `AI.md` alone, write a four-part task and explain why the good example beats the bad one.

### Implementation for User Story 1

- [X] T005 [US1] Write the «Постановка задачи» part in `AI.md` in plain Russian listing exactly four parts with the constraints from `specs/007-ai-interaction/data-model.md`: цель; границы; критерии готовности; что не трогать
- [X] T006 [US1] Write the «Примеры» part in `AI.md` with one short good example that includes all four parts and one short bad example that lacks boundaries/readiness (e.g. vague «сделай форму лучше»), per `specs/007-ai-interaction/research.md` and `contracts/ai.md`

**Checkpoint**: US1 readable alone

---

## Phase 4: User Story 2 - Обязательные правила для AI (Priority: P2)

**Goal**: AI knows mandatory rules and where Spec Kit / do-not-touch live

**Independent Test**: From `AI.md`, answer: commit without request? full Spec Kit here or in ARCHITECTURE? invent repo facts?

### Implementation for User Story 2

- [X] T007 [US2] Write the «Обязательные правила» part in `AI.md` covering: read `AGENTS.md`, `ARCHITECTURE.md`, and `AI.md` before edits; do not invent repo facts or journal lines in `homework_1/REPORT.md`; commit and push only on explicit human request; for behaviour change and do-not-rewrite/module boundaries, follow `ARCHITECTURE.md` without copying that order or lists in full — per `specs/007-ai-interaction/data-model.md` and `research.md`

**Checkpoint**: US1 and US2 readable

---

## Phase 5: User Story 3 - Роли и ссылка из AGENTS (Priority: P3)

**Goal**: Roles research/coder/tester are defined; `AGENTS.md` links here; roles no longer «not described»

**Independent Test**: Map three prompts to research, coder, tester; open `AI.md` from `AGENTS.md` in one hop.

### Implementation for User Story 3

- [X] T008 [P] [US3] Write the «Роли» part in `AI.md` with research (read-only, stop when confirmed), coder (one production slice, no tests, build before handoff), tester (one kind of tests after green coder build, no production edits), and parent does not edit production code when roles are used — per `specs/007-ai-interaction/research.md`
- [X] T009 [P] [US3] Update «Граница» in `AGENTS.md` to link to `ARCHITECTURE.md` and `AI.md`, remove «роли пока не описаны», and do not paste the body of `AI.md` — per T003 notes and `specs/007-ai-interaction/data-model.md`

**Checkpoint**: Roles + AGENTS link done

---

## Phase 6: Polish & Cross-Cutting Concerns

- [X] T010 Confirm `AI.md` has no full Spec Kit copy, no full do-not-touch/module map copy, no launch commands, and no beginner-section duplicate, per `specs/007-ai-interaction/contracts/ai.md`
- [X] T011 Walk `AI.md` and the `AGENTS.md` link against scenarios 1–4 in `specs/007-ai-interaction/quickstart.md` and fix only those files until each scenario passes. Do not start the application

---

## Dependencies & Execution Order

- Setup → Foundational → US1 → US2 → US3 → Polish
- T001–T003 parallel; T008 and T009 parallel after T007; T005–T007 sequential in `AI.md`

## Implementation Strategy

### MVP

Setup + Foundational + US1 (template + examples), then stop and validate.

### Incremental

1. Skeleton `AI.md`
2. Task template + examples (MVP)
3. Mandatory AI rules
4. Roles + AGENTS link
5. Quickstart polish

## Notes

- Do not edit frontend/backend/compose
- Do not commit unless asked
- Do not start the application
