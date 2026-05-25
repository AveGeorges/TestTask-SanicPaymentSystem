# Payment System API (Sanic + SQLAlchemy)

Асинхронное REST API приложение для управления пользователями, счетами и платежами.

## Стек технологий
- **Framework:** Sanic
- **ORM:** SQLAlchemy 2.0 (Async)
- **Database:** PostgreSQL
- **Migrations:** Alembic
- **Validation:** Pydantic v2
- **Auth:** JWT (python-jose) + bcrypt
- **Containerization:** Docker Compose

## Учетные данные по умолчанию (только для dev!)

> ⚠️ Эти учётки создаёт `migrations/seed.py`. В production скрипт откажется работать (`ENV=production`).

### Пользователь
- **Email:** `user@example.com`
- **Password:** `user123`

### Администратор
- **Email:** `admin@example.com`
- **Password:** `admin123`

## Запуск проекта

### 1. С использованием Docker Compose (Рекомендуется)
1. Скопируйте `.env.example` в `.env` и **обязательно** замените `SECRET_KEY` и `WEBHOOK_SECRET_KEY`:
   ```bash
   cp .env.example .env
   # SECRET_KEY должен быть не короче 32 символов
   # сгенерировать: openssl rand -hex 32
   ```
2. Запустите контейнеры:
   ```bash
   docker-compose up --build
   ```
3. После запуска выполните миграции и сидирование (в другом терминале):
   ```bash
   docker-compose exec app alembic revision --autogenerate -m "Initial"
   docker-compose exec app alembic upgrade head
   docker-compose exec app python migrations/seed.py
   ```

### 2. Без Docker Compose
Требуется установленный PostgreSQL.
1. Виртуальное окружение и зависимости:
   ```bash
   python -m venv venv
   source venv/bin/activate  # или venv\Scripts\activate на Windows
   pip install -r requirements.txt
   ```
2. Скопируйте `.env.example` в `.env`, задайте свой `DATABASE_URL` и **сильные** секреты.
3. Миграции:
   ```bash
   alembic revision --autogenerate -m "Initial"
   alembic upgrade head
   ```
4. Тестовые данные:
   ```bash
   python migrations/seed.py
   ```
5. Запуск:
   ```bash
   python app/main.py
   ```

## Переменные окружения

Полный список — в `.env.example`. Самое важное:

| Переменная | Обязательна | Описание |
|---|---|---|
| `DATABASE_URL` | да | `postgresql+asyncpg://user:pass@host:5432/db` |
| `SECRET_KEY` | да, ≥32 симв. | Подпись JWT |
| `WEBHOOK_SECRET_KEY` | да, ≥16 симв. | Ключ HMAC для вебхука |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | нет (30) | Время жизни JWT |
| `ENV` | нет (`development`) | `production` блокирует seed |
| `DEBUG` | нет (`false`) | См. ниже про production |
| `RATE_LIMIT_LOGIN_PER_MINUTE` | нет (5) | Лимит запросов на `/auth/login` с одного IP |
| `RATE_LIMIT_WEBHOOK_PER_MINUTE` | нет (60) | Лимит запросов на `/payments/webhook` с одного IP |
| `CORS_ALLOWED_ORIGINS` | нет | CSV списка origin'ов; пусто = `*` |

Приложение **не запустится**, если `SECRET_KEY` или `WEBHOOK_SECRET_KEY` пустые или короче минимума — это сделано намеренно, чтобы случайные дефолты не утекли в production.

## Эндпоинты

| Метод | Путь | Доступ | Описание |
|---|---|---|---|
| POST | `/auth/login` | public (rate-limited) | Получить JWT |
| POST | `/auth/logout` | user | Инкрементирует `token_version` → все старые токены становятся невалидны |
| GET | `/users/me` | user | Данные о себе |
| GET | `/users/me/accounts` | user | Свои счета |
| GET | `/users/me/payments` | user | Свои платежи |
| GET | `/admin/me` | admin | Данные текущего админа |
| POST | `/admin/users` | admin | Создать пользователя |
| PATCH | `/admin/users/<id>` | admin | Обновить пользователя (смена пароля инвалидирует его сессии) |
| DELETE | `/admin/users/<id>` | admin | Удалить пользователя (каскад на счета и платежи) |
| GET | `/admin/users` | admin | Список всех пользователей со счетами |
| POST | `/payments/webhook` | подпись HMAC | Эмуляция вебхука платёжной системы |
| GET | `/health` | public | Readiness/liveness |

## Подпись вебхука

Подпись формируется как **HMAC-SHA256** от канонической строки с ключом `WEBHOOK_SECRET_KEY`.

Канонизация:
1. Берутся все поля payload **кроме `signature`**.
2. Ключи сортируются по алфавиту.
3. Собирается строка `key1=value1|key2=value2|...` (разделитель `=` и `|` критичен — без него `account_id=1, amount=10` и `account_id=11, amount=0` дали бы одну и ту же подпись).
4. От строки берётся `HMAC-SHA256` с ключом `WEBHOOK_SECRET_KEY`.

Пример (Python):
```python
import hmac, hashlib

payload = {
    "transaction_id": "tx-123",
    "account_id": 5,
    "user_id": 1,
    "amount": "100.00",
}
msg = "|".join(f"{k}={payload[k]}" for k in sorted(payload)).encode()
signature = hmac.new(secret_key.encode(), msg, hashlib.sha256).hexdigest()
```

Подпись сравнивается через `hmac.compare_digest` (constant-time) — это защищает от timing-атак.

---

## Production-чеклист

> Раздел перечисляет операционные вопросы, которые **не контролируются кодом приложения** и должны быть закрыты на уровне деплоя.

### 1. HTTPS / TLS — обязательно
JWT передаётся в заголовке `Authorization: Bearer ...`. По plain HTTP его можно перехватить (Wi-Fi-сниффер, прокси) и **полностью повторить запрос от имени пользователя** — никаких CSRF-токенов или подписей запроса нет.

В production обязательно:
- Терминировать TLS на reverse-proxy (nginx, traefik, ALB и т.п.) **перед** Sanic.
- Не пробрасывать сырой HTTP-порт 8000 наружу.
- Включить HSTS (заголовок `Strict-Transport-Security` уже добавляется приложением при `ENV=production`).

Если терминатор TLS стоит впереди, не забыть пробросить `X-Forwarded-For` — rate-limiter использует именно его для определения IP клиента.

### 2. `DEBUG=false` в production
По умолчанию `DEBUG=false`. **Никогда** не включайте `DEBUG=true` в production:
- При 500-ках Sanic возвращает полный traceback со структурой проекта.
- Включается access-log, что замусоривает stdout.

Управляется через env-переменную, в коде поведения нет.

### 3. Ротация JWT-ключей с grace-периодом

Сейчас `utils/auth.py` использует **один** `SECRET_KEY` — смена ключа разлогинит всех пользователей сразу. В production нужен grace-период:

- Хранить пару `SECRET_KEY` (текущий) + `SECRET_KEY_PREVIOUS` (или массив с `kid`).
- Подписывать новые токены **только** текущим ключом.
- При верификации перебирать оба (или выбирать по `kid` из header'а) — старые токены доживают до своего `exp`, затем старый ключ удаляется.

Ротация должна быть автоматизирована (Vault / AWS Secrets Manager / Doppler) — плановая (по таймеру) и аварийная (при подозрении на утечку). В текущем коде функционал отсутствует, потребуется расширить `decode_access_token`.

### 4. Распределённый rate-limit через Redis

`app/utils/ratelimit.py` хранит счётчики **в памяти процесса**. В кластере это даёт:
- Реальный лимит = N × `RATE_LIMIT_*` (по числу воркеров/pod'ов).
- Обнуление счётчиков при рестарте — атакующий обходит лимит через rolling-restart.

В production нужно вынести счётчики во внешний backend. Варианты по убыванию приоритета: Redis (`ZADD` / `ZREMRANGEBYSCORE` в Lua-скрипте для атомарности) → Nginx `limit_req_zone` → API Gateway / WAF (Cloudflare, AWS WAF). Интерфейс `rate_limit(...)`-декоратора можно сохранить, переписав только тело `SlidingWindowLimiter.hit()`.

Хорошая практика — оставить in-memory лимитер как «защиту последнего рубежа» и сверху накинуть сетевой rate-limit.

### 5. Аудит-лог в отдельное хранилище

`logging.basicConfig` пишет в **stdout контейнера**. Для production этого мало: логи теряются при рестарте, критичные события перемешаны с обычными, нет ретеншна и алертов.

Что нужно добавить:

1. **JSON-форматтер** (`python-json-logger`) — поля `event_type`, `user_id`, `ip`, `transaction_id` индексируются в коллекторе.
2. **Сборщик stdout → внешнее хранилище**: Fluent Bit / Vector → Loki / Elasticsearch / CloudWatch.
3. **Разделение каналов**: обычные логи → ELK/Loki; security-события (login, logout, admin-действия, webhook) → отдельный append-only стрим (Kafka / S3 / выделенный индекс ES).
4. **Алерты**: failed login spike, invalid webhook signature, admin-действия в нерабочее время, 5xx в `payments`.
5. **Correlation ID**: middleware с `X-Request-ID` + `LoggerAdapter` — все логи одного запроса связаны.

В коде уже сделана половина — именованные логгеры `auth` / `admin` / `payments` и структурированные сообщения. Остальное — задача инфраструктуры.

### 6. Прочее
- Reverse-proxy с rate-limit на уровне сети (in-memory лимитер — нижняя граница).
- Не подключать volume `.:/app` из dev-compose к production.
- Миграции — отдельный шаг CI/CD, не на старте приложения.
- Мониторинг (Prometheus + Grafana): метрики Sanic, пул соединений SQLAlchemy, error rate, p95 latency.

---

## Архитектурные решения по файлам

### `app/main.py`
- **Blueprint-композиция** (`auth`, `users`, `admin`, `payments`) — каждая зона ответственности изолирована и тестируется отдельно.
- **`@app.middleware("response")` security headers** — `X-Content-Type-Options: nosniff` (запрещает MIME-sniffing), `X-Frame-Options: DENY` (защита от clickjacking), `Referrer-Policy: no-referrer`, `Cache-Control: no-store`. HSTS включается только при `ENV=production`, чтобы локальный HTTP не «залипал».
- **CORS** настраивается через env (`CORS_ALLOWED_ORIGINS`), пустое значение = `*` (только для dev).

### `app/config/settings.py`
- **`SECRET_KEY` и `WEBHOOK_SECRET_KEY` без дефолтов и с `min_length`** — приложение **падает на старте**, если секреты не заданы или слишком короткие. Защищает от ситуации «забыли .env — поехали с предсказуемым ключом из репозитория».

### `app/database/db.py`
- **`expire_on_commit=False`** — после `commit()` к атрибутам ORM-объектов можно обращаться без повторного SELECT.

### `app/models/models.py`
- **`Numeric(18, 2)` для денег (`balance`, `amount`)** — точная десятичная арифметика.
- **`String(N)` с явной длиной** — `email(255)`, `transaction_id(64)`, `full_name(255)`. Запрещает клиенту прислать строку на 1 ГБ.
- **`token_version`** на `User` — счётчик, который инкрементится при logout / смене пароля. JWT валиден только если его `tv` совпадает с текущим в БД. Это даёт **revocation** без отдельной таблицы blocklist.
- **`Account.id, autoincrement=False`** — ID счёта приходит от внешней платёжной системы. Отключение autoincrement предотвращает рассинхронизацию sequence PostgreSQL с реально занятыми значениями.
- **`unique=True, index=True` на `transaction_id`** — главная защита от двойной обработки платежа при гонке вебхуков.

### `app/schemas/schemas.py`
- **Декомпозиция DTO** — `UserBase`, `UserCreate`, `UserUpdate`, `UserResponse`, `UserWithAccountsResponse`.
- **`Field(min_length=8, max_length=72)` для пароля** — минимум защищает от слабых паролей, максимум учитывает ограничение bcrypt (72 байта; всё, что выше, молча обрезается).
- **`Field(gt=0)` для `amount`** — нельзя «прислать» отрицательный платёж и списать деньги.
- **`Field(min_length=64, max_length=64)` для `signature`** — длина hex-SHA256 фиксирована.
- **`Decimal` (`MoneyAmount`)** — в Pydantic корректно валидирует точность; в JSON выгружается как строка через `model_dump(mode="json")`.

### `app/utils/auth.py`
- **`_DUMMY_HASH`** — заранее посчитанный bcrypt-хеш, используется в `verify_dummy_password()` для защиты от **timing-атак**.

### `app/utils/guards.py`
- **Проверка `token_version` (`tv` claim)** — токен валиден только пока `tv` в нём совпадает с тем, что лежит в БД. Logout / смена пароля инкрементят его → все старые токены инвалидируются мгновенно.
- **Декораторы `@authorized` / `@admin_required`** — невозможно забыть auth-проверку «по случайности».
- **Жёсткие проверки типа `tv`** (`isinstance(int)`) — токен с подменённой структурой отбрасывается.

### `app/utils/ratelimit.py`
- **Sliding-window limiter в памяти** — простой и быстрый. Подходит для одного процесса.
- **Ключ = `endpoint + IP`** — лимиты не пересекаются между эндпоинтами.
- **Использует `X-Forwarded-For`** при наличии — корректно работает за reverse-proxy.
- ⚠️ В кластере (несколько worker'ов / pod'ов) нужно заменить на Redis-backend.

### `app/services/auth_service.py`
- **`verify_dummy_password(password)` при отсутствии user'а** — выравнивает время ответа на «есть/нет такого email».
- **JWT payload содержит `sub`, `is_admin`, `tv`** — минимальный набор для авторизации + revocation.
- **Логирование successful/failed login** — для аудита и обнаружения brute-force атак.

### `app/routes/auth.py`
- **`@rate_limit(_login_limiter)`** — защита от перебора паролей.
- **`POST /auth/logout`** — клиент может явно отозвать свои токены (инкремент `token_version`). Без этого скомпрометированный токен жил бы до `exp`.
- **Generic error** `"Incorrect email or password"` — не раскрывает, существует ли email.

### `app/routes/admin.py`
- **Email-уникальность через `try/except IntegrityError`** — БД, а не код, гарантирует уникальность. Race conditions недостижимы. Возвращаем `409 Conflict`.
- **Смена пароля → `token_version + 1`** — все сессии пользователя моментально инвалидируются.
- **`session.begin()` обёртка** — атомарный rollback при любом исключении.
- **`result.rowcount == 0 → 404`** — отличаем «нет такой строки» от «обновили».
- **`exclude_unset=True`** — PATCH-семантика, не затирает поля, которые клиент не передал.
- **`selectinload(User.accounts)`** — eager loading, защита от N+1 (в async вообще невозможно делать lazy load).
- **Логирование действий админа** — для аудита (кто, кого, когда, что менял).

### `app/routes/payments.py`
- **HMAC-SHA256 + `hmac.compare_digest`** — защита от length-extension (отличает обычный SHA256(key+msg) и от timing-атак).
- **Канонизация с разделителем** (`key=value|key=value`) — исключает коллизии конкатенации.
- **Идемпотентность платежей через три механизма**:
  1. Fast-path SELECT по `transaction_id` (для типовых ретраев).
  2. **`SELECT ... FOR UPDATE`** (`with_for_update=True`) на строке Account — row-level lock в БД, параллельные обработки одного счёта сериализуются.
  3. **`UNIQUE` индекс на `Payment.transaction_id` + `try/except IntegrityError`** — последняя линия обороны от гонки.
- **Проверка `account.user_id != body.user_id`** — нельзя зачислить деньги на чужой счёт даже с валидной подписью.
- **`@rate_limit(_webhook_limiter)`** — защита от флуда невалидными подписями.
- **Логирование всех webhook'ов** — invalid signature, mismatched account, успешные платежи.

### `migrations/seed.py`
- **`if settings.is_production`** → отказ запускаться. Защита от того, чтобы кто-то случайно не создал админа `admin@example.com / admin123` в production. Обходится только явным `ALLOW_SEED_IN_PRODUCTION=1`.
- **Сид целиком в одном `session.begin()`** — атомарный rollback при ошибке.

### `Dockerfile`
- **`python:3.11-slim`** — минимальный образ.
- **Non-root user** (`USER appuser`) — exploit внутри Python-кода не получает root в контейнере.
- **`COPY --chown=appuser:app`** — файлы принадлежат непривилегированному пользователю.

### `docker-compose.yml`
- **Healthcheck для БД + `depends_on.condition: service_healthy`** — приложение стартует только когда PostgreSQL реально готов принимать соединения, а не когда процесс просто запустился.

