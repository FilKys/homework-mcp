# Quickstart: Структура и границы

Проверка [ARCHITECTURE.md](../../ARCHITECTURE.md) и раздела «Граница» в [AGENTS.md](../../AGENTS.md) по [spec.md](./spec.md) и [contracts/architecture.md](./contracts/architecture.md).

Приложение не запускается.

## Предусловия

- В корне есть `ARCHITECTURE.md`.
- В `AGENTS.md` в «Граница» есть ссылка на него.

## Сценарии

1. Открыть только `ARCHITECTURE.md`. За ≤5 минут назвать `frontend/`, `backend/`, `docker-compose.yml`, `specs/` и ответственность каждого.
2. По тому же файлу: `homework_1/REPORT.md`, `frontend/dist`, `frontend/node_modules` не переписывают целиком; правка только страницы не трогает `backend/`; смена поведения начинается со Spec Kit.
3. В файле есть правило: коммит и push только по явной просьбе. Нет ролей research/coder/tester, нет команд запуска, нет внутренних пакетов.
4. Из `AGENTS.md` за один переход открыть `ARCHITECTURE.md`. Тело документа в `AGENTS.md` не скопировано.
