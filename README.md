# Контрольная работа 3

## Подготовка

```
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python init_db.py
```

## Запуск

```
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

## Задание 6.1

GET `/login` с HTTP Basic. Без заголовка Authorization или с неверной парой — 401 и заголовок `WWW-Authenticate: Basic`.

Пример:

```
curl -u логин:пароль http://127.0.0.1:8000/login
```

---

## Задание 6.2

Модели пользователя в `models.py` (`UserBase`, `User`, `UserInDB`). Пароли только в виде bcrypt-хеша в БД. Зависимость `auth_user` в `auth.py`: проверка логина и пароля, `secrets.compare_digest` для сравнения имён при переборе строк из SQLite.

POST `/register` — JSON `username`, `password`, опционально `role` (`admin` | `user` | `guest`, по умолчанию `guest`).

GET `/login` — то же, что в 6.1, успех: `{"message": "Welcome, <username>!"}`.

---

## Задание 6.3

Режим `DEV`: `/docs` и `/openapi.json` только с Basic (`DOCS_USER` / `DOCS_PASSWORD`), эндпоинты не попадают в OpenAPI-схему (`include_in_schema=False`). `/redoc` в DEV отключён (404).

Режим `PROD`: `/docs`, `/openapi.json`, `/redoc` — 404, схема через эти URL недоступна.

---

## Задание 6.4

POST `/login` (JSON) — выдача JWT при верном пароле. Ошибка логина в духе задания: неверные данные обрабатываются как в блоке 6.5 (см. ниже).

GET `/protected_resource` — только заголовок `Authorization: Bearer <токен>`.

---

## Задание 6.5

POST `/register` — лимит 1 запрос в минуту с одного IP; при превышении — 429 и `{"detail": "Too many requests"}`.

POST `/login` (JSON) — лимит 5 запросов в минуту; 429 с тем же текстом.

Ответы: пользователь уже есть — 409 `User already exists`; нет пользователя — 404 `User not found`; неверный пароль — 401 `Authorization failed`; успешная регистрация — 201 `New user created`; успешный логин — `access_token` и `token_type: bearer`.

---

## Задание 7.1 и 8.1

Роли задаются при регистрации полем `role`, попадают в таблицу `users` и в JWT.

GET `/protected_resource` — доступ только для ролей `admin` и `user` (у `guest` будет 403).

---

## Задание 8.2

Эндпоинты (все без JWT):

- POST `/todos` — тело: `title`, `description`; ответ 201 с созданной записью, `completed` изначально false.
- GET `/todos/{id}` — одна запись или 404.
- PUT `/todos/{id}` — тело: `title`, `description`, `completed`; обновлённая запись или 404.
- DELETE `/todos/{id}` — удаление или 404.

Примеры:

```
curl -X POST http://127.0.0.1:8000/todos -H "Content-Type: application/json" -d '{"title":"t","description":"d"}'
curl http://127.0.0.1:8000/todos/1
```
