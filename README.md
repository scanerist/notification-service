# Notification Service

Сервис асинхронной отправки уведомлений через `email`, `telegram`, `sms`.
Интеграции с реальными провайдерами заменены заглушкой: воркер «имитирует»
отправку (логирует факт) и обновляет статус уведомления в базе данных.

Идея в асинхронности на уровне архитектуры: HTTP-запрос не ждёт отправки —
API кладёт задачу в очередь и сразу отвечает `201 queued`, а отдельный воркер
обрабатывает её и проставляет финальный статус `sent` / `failed`.

## Стек

- Python 3.13
- Flask (async-вьюхи) + Blueprint + application factory `create_app()`
- Celery + Redis (воркер — отдельный процесс, async-ядро через `asyncio.run`)
- PostgreSQL + SQLAlchemy 2.0 (async) + asyncpg
- Alembic (async env)
- Pydantic v2 + pydantic-settings
- structlog — структурированные JSON-логи в stdout
- pytest, ruff, ty
- uv (менеджер зависимостей)
- Docker + docker compose

## Архитектура

Поток обработки запроса:

```text
HTTP POST /api/v1/notifications
  ↓
Flask route (async)
  ↓
Pydantic-валидация (тип + корректность recipient)
  ↓
Use case (CreateNotification)
  ↓
Repository → PostgreSQL: status = queued      ──► ответ 201 { id, status: queued }
  ↓
Celery task в очередь через Redis
  ↓
Worker (отдельный процесс): имитация отправки
  ↓
Repository → PostgreSQL: status = sent / failed (+ error_text при ошибке)
```

Код разбит на слои:

- `app/domain` — чистый слой: enum'ы, константы, контракты задач. Не зависит от Flask, SQLAlchemy, Celery.
- `app/api` — HTTP-роуты и Pydantic-схемы (DTO).
- `app/application` — use case'ы бизнес-логики.
- `app/infrastructure` — SQLAlchemy-модели, async session factory, репозитории.
- `app/workers` — Celery-приложение и задачи.

Структура проекта:

```text
app/
├─ domain/            enum'ы, константы, контракты
├─ api/
│  ├─ routes/         health, notifications (async-вьюхи)
│  └─ schemas/        Pydantic-DTO + валидация recipient
├─ application/
│  └─ use_cases/      create / get / list
├─ infrastructure/
│  └─ db/             session, models, repositories
├─ workers/           celery_app + tasks/send_notification
└─ core/              config (pydantic-settings)
migrations/           alembic (async env) + версии
tests/                pytest (валидация, API, задачи воркера)
```

## Запуск

Нужен установленный Docker с поддержкой `docker compose`.

```bash
cp .env.example .env
docker compose up --build -d
```

Поднимаются сервисы:

| Сервис    | Назначение                                   | Порт  |
|-----------|----------------------------------------------|-------|
| `db`      | PostgreSQL 16                                | 5432  |
| `redis`   | брокер задач Celery                          | 6379  |
| `migrate` | one-shot: `alembic upgrade head`, затем выход | —     |
| `api`     | Flask + gunicorn                             | 5000  |
| `worker`  | Celery worker (очередь `notifications`)      | —     |
| `flower`  | мониторинг Celery                            | 5555  |

`api` и `worker` стартуют только после успешного завершения `migrate`
(`depends_on: condition: service_completed_successfully`), поэтому схема БД
всегда готова до приёма запросов.

Проверки:

```bash
curl http://localhost:5000/health          # {"status":"ok"}
# мониторинг очереди:                        http://localhost:5555
```

Логи и остановка:

```bash
docker compose logs -f api worker           # смотреть логи
docker compose down                         # остановить
docker compose down -v                      # остановить и удалить данные БД (volume)
```

## Переменные окружения

Все переменные лежат в `.env.example`. Используется вложенный формат через `__`
(двойное подчёркивание = вложенность секций конфига).

```env
APP__NAME=notification-service
APP__ENV=local
APP__DEBUG=true
APP__TESTING=false
APP__LOG_LEVEL=INFO

POSTGRES__HOST=db
POSTGRES__PORT=5432
POSTGRES__USER=postgres
POSTGRES__PASSWORD=postgres
POSTGRES__DATABASE=notifications

REDIS__HOST=redis
REDIS__PORT=6379
REDIS__DB=0
REDIS__RESULT_DB=1

CELERY__TASK_ALWAYS_EAGER=false
CELERY__TASK_EAGER_PROPAGATES=true
CELERY__WORKER_PREFETCH_MULTIPLIER=1
CELERY__TASK_TIME_LIMIT=60
CELERY__TASK_SOFT_TIME_LIMIT=30
```

## Модель данных

Таблица `notifications`:

| Поле          | Тип            | Описание                                   |
|---------------|----------------|--------------------------------------------|
| `id`          | UUID           | первичный ключ                             |
| `type`        | enum           | `email` / `telegram` / `sms`               |
| `recipient`   | str            | адрес/номер/username получателя            |
| `subject`     | str \| null    | тема (опционально)                         |
| `message`     | text           | текст уведомления                          |
| `channel_data`| json \| null   | произвольные данные канала (опционально)   |
| `status`      | enum           | `pending` / `queued` / `sent` / `failed`   |
| `error_text`  | text \| null   | текст ошибки при `failed`                  |
| `created_at`  | timestamptz    | время создания                             |
| `updated_at`  | timestamptz    | время обновления                           |

Жизненный цикл статуса: `queued` (при создании) → `sent` / `failed` (после обработки воркером).

## Валидация

Обязательные поля: `type`, `recipient`, `message`. Поле `recipient` проверяется
в зависимости от `type`:

- `email` — корректный email (`EmailStr`);
- `sms` — телефон в формате E.164 (например `+79991234567`);
- `telegram` — `@username` (5–32 символа) или числовой `chat_id`.

При нарушении API возвращает `422` с описанием ошибок.

## API

Базовый префикс: `/api/v1/notifications`.

### Создать уведомление

```bash
curl -X POST http://localhost:5000/api/v1/notifications \
  -H "Content-Type: application/json" \
  -d '{
    "type": "email",
    "recipient": "user@example.com",
    "subject": "Hello",
    "message": "Email notification"
  }'
```

Ответ `201`:

```json
{
  "id": "d3f2d7c5-d0ef-4c93-a580-2b6c6c0e1a7c",
  "status": "queued"
}
```

Telegram:

```bash
curl -X POST http://localhost:5000/api/v1/notifications \
  -H "Content-Type: application/json" \
  -d '{"type": "telegram", "recipient": "@username", "message": "Telegram notification"}'
```

SMS:

```bash
curl -X POST http://localhost:5000/api/v1/notifications \
  -H "Content-Type: application/json" \
  -d '{"type": "sms", "recipient": "+79991234567", "message": "SMS notification"}'
```

### Получить уведомление по id

```bash
curl http://localhost:5000/api/v1/notifications/d3f2d7c5-d0ef-4c93-a580-2b6c6c0e1a7c
```

Ответ `200` (через секунду после создания статус станет `sent`):

```json
{
  "id": "d3f2d7c5-d0ef-4c93-a580-2b6c6c0e1a7c",
  "status": "sent",
  "error": null
}
```

Если уведомление не найдено — `404`:

```json
{ "error": "Notification not found" }
```

### Список уведомлений (фильтр + пагинация)

```bash
curl "http://localhost:5000/api/v1/notifications?status=queued&limit=10&offset=0"
```

Query-параметры (все опциональны):

- `status` — фильтр по статусу (`pending` / `queued` / `sent` / `failed`);
- `limit` — размер страницы, 1–100 (по умолчанию 20);
- `offset` — смещение, ≥ 0 (по умолчанию 0).

Ответ `200`:

```json
{
  "items": [
    {
      "id": "d3f2d7c5-d0ef-4c93-a580-2b6c6c0e1a7c",
      "status": "queued",
      "error": null,
      "created_at": "2026-05-24T12:00:00Z",
      "updated_at": "2026-05-24T12:00:00Z"
    }
  ],
  "meta": { "total": 1, "limit": 10, "offset": 0 }
}
```

Коды ошибок: `422` — невалидное тело запроса; `400` — некорректные `limit`/`offset`/`status`; `404` — уведомление не найдено.

## Логирование

Логи пишутся в stdout в JSON-формате (structlog). Ключевые события:

- `http_create_notification_received` — принят HTTP-запрос;
- `notification_queued` — уведомление сохранено и поставлено в очередь;
- `worker_task_received` — воркер получил задачу;
- `notification_provider_sent` — заглушка «отправила» уведомление;
- `notification_sent` — статус обновлён на `sent`;
- `notification_failed` — ошибка обработки, статус `failed`.

## Миграции

Миграции применяются автоматически сервисом `migrate` при `docker compose up`
(он выполняет `alembic upgrade head` и завершается, после чего стартуют `api`/`worker`).

Запустить миграции вручную:

```bash
docker compose run --rm migrate            # в Docker
# или локально:
uv run alembic upgrade head
```

Создать новую миграцию по изменениям моделей:

```bash
uv run alembic revision --autogenerate -m "message"
```

## Разработка и тесты

Проект использует [uv](https://docs.astral.sh/uv/). Установка зависимостей и запуск тестов:

```bash
uv sync                 # создаст .venv и поставит зависимости (включая dev)
uv run pytest           # запустить тесты
```

> Примечание: тесты гоняются локально через `uv`. В Docker-образ dev-зависимости
> (включая `pytest`) не ставятся (`uv sync --no-dev`), поэтому `pytest` в контейнере недоступен.


Линтер и тайпчекер:

```bash
uv run ruff check .     # линт
uv run ruff format .    # форматирование
uv run ty check         # проверка типов
```

Установить git-хуки pre-commit (ruff + ty):

```bash
uv run pre-commit install
```
