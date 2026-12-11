# Контракт файлов-примеров — срез 007

## `mcp.json`

Путь: `mcp.json` в корне репозитория. Содержимое совпадает с блоком в README:

```json
{
  "mcpServers": {
    "specserver": {
      "url": "http://127.0.0.1:8080/mcp"
    }
  }
}
```

Куда копировать (текст README, не другой адрес):

- `~/.cursor/mcp.json`
- `.cursor/mcp.json` в проекте агента

Для ZCode URL тот же: Streamable HTTP, `http://127.0.0.1:8080/mcp`. Файл в корне этот сервер к IDE не подключает.

## `.env.example`

Путь: `.env.example` в корне. Свой `.env` не коммитится (уже в `.gitignore`).

```text
# Пути внутри контейнера. Том compose по-прежнему ./work → /work.
# Менять WORK_ROOT имеет смысл только вместе с volumes.
WORK_ROOT=/work
SPECKIT_SKELETON=/opt/speckit-skeleton
```

## `docker-compose.yml`

Секция `environment` сервиса `specserver`:

```yaml
environment:
  WORK_ROOT: ${WORK_ROOT:-/work}
  SPECKIT_SKELETON: ${SPECKIT_SKELETON:-/opt/speckit-skeleton}
```

Без файла `.env` оба значения те же, что сейчас дают Dockerfile и `create_app`. `ports` и `volumes` не меняются.
