# Контракт MCP — срез 004 (следующие незаблокированные задачи)

## Инструмент `next_tasks`

Назначение: одним запросом получить очередь незакрытых задач фичи, которые можно брать сейчас.

```jsonc
{
  "jsonrpc": "2.0", "id": 1, "method": "tools/call",
  "params": {
    "name": "next_tasks",
    "arguments": {
      "feature": "<номер фичи, «номер-имя» или пусто>",
      "project": "<относительный путь или null>"
    }
  }
}
```

| Аргумент | Обязателен | Значение |
| --- | --- | --- |
| `feature` | нет | номер фичи или имя каталога «номер-имя»; пустая строка, `null` или пробелы — фича текущей ветки выбранного проекта |
| `project` | нет | относительный путь проекта внутри `/work`; правила `projects` среза 001 |

### Успех

```jsonc
{
  "project": "<имя проекта>",
  "feature": "004-next-tasks",            // имя каталога фичи
  "kind": "next_tasks",
  "source": "branch",                      // "name" — фича названа явно, "branch" — взята из ветки
  "branch": "004-next-tasks",              // имя ветки; "" при source="name"
  "checkpoint": {                          // фаза, на которую опирается очередь
    "id": "setup",                         // "setup" | "foundational" | "US<n>" | "phase-<N>"
    "title": "Setup (Shared Infrastructure)",
    "done": 1,                             // отмеченные задачи фазы
    "total": 3                             // все задачи фазы
  },
  "tasks": [                               // открытые задачи фазы, которые идут по порядку
    {"id": "T002", "text": "Implement …", "parallel": false, "file": "src/specserver/queue.py", "phase": "setup"}
  ],
  "parallel": [                            // открытые задачи той же фазы с пометкой [P]
    {"id": "T003", "text": "Unit test …", "parallel": true, "file": "tests/unit/test_queue.py", "phase": "setup"}
  ],
  "done": false,
  "message": ""
}

// все задачи отмечены
{
  "project": "…", "feature": "…", "kind": "next_tasks", "source": "name", "branch": "",
  "checkpoint": {"id": "US2", "title": "User Story 2 - …", "done": 4, "total": 4},
  "tasks": [], "parallel": [],
  "done": true,
  "message": "открытых задач нет; последняя пройденная фаза: US2"
}
```

Правила:

- Очередь строится по первой незакрытой ранней фазе в порядке документа (`setup` и `foundational` — как они идут в `tasks.md`). Пока в ранней фазе есть открытая задача, задачи историй в ответ не входят.
- Когда ранние фазы закрыты, очередь — открытые задачи самой ранней незакрытой истории в порядке документа. Отмеченные истории пропускаются.
- Задача входит либо в `tasks`, либо в `parallel`; `parallel` — задачи с `[P]`. Каждая строка несёт `id`, `text`, `parallel`, `file` (первый путь файла в тексте или `""`) и `phase` (идентификатор фазы).
- `checkpoint` — фаза очереди; при `done=true` — последняя фаза документа. Нет ни одной фазы — `checkpoint: null`, `message: "открытых задач нет"`.

### Отказы

```jsonc
{"error": "feature_required", "reason": "branch_unreadable", "message": "назовите фичу: ветка проекта не читается"}
{"error": "feature_required", "reason": "branch_not_feature", "message": "назовите фичу: ветка <имя> не называет фичу"}
{"error": "feature_required", "reason": "no_branch", "message": "назовите фичу: у проекта нет текущей ветки"}
{"error": "not_found", "message": "фича не найдена: <feature>"}
{"error": "ambiguous_feature", "features": ["004-pay", "004-refund"]}
```

- Пустое `feature`: ветка берётся из `.git/HEAD` выбранного проекта и должна иметь вид «номер-имя» (`<число>-<слова>`); фича — каталог с этим номером в `specs/`. Ветка не читается (нет `.git/HEAD`, detached HEAD, `.git` — файл или symlink наружу проекта, файл нечитаем) или не называет фичу — `feature_required`; каталог не выбирается сам.
- Явное `feature` неверного вида или без каталога — `not_found`; несколько каталогов с одним номером — `ambiguous_feature` (также для ветки).
- Отказы проекта — как у `projects` (`ambiguous`, `not_a_project`, `outside_root`).
