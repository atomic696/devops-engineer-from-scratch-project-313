# Деплой приложения на PaaS (Devops)

[![hexlet-check](https://github.com/atomic696/devops-engineer-from-scratch-project-313/actions/workflows/hexlet-check.yml/badge.svg)](https://github.com/atomic696/devops-engineer-from-scratch-project-313/actions)
[![CI](https://github.com/atomic696/devops-engineer-from-scratch-project-313/actions/workflows/ci.yml/badge.svg)](https://github.com/atomic696/devops-engineer-from-scratch-project-313/actions/workflows/ci.yml)

Создайте и задеплойте веб-приложение, подключите базу данных и настройте мониторинг ошибок

Учебный проект Хекслета: https://ru.hexlet.io/programs/devops-engineer-from-scratch

## Стек

- Python
- FastAPI / Uvicorn
- PostgreSQL / SQLite
- Sentry
- uv
- Make

## Установка и локальный запуск

Для локального запуска потребуются установленные [uv](https://docs.astral.sh/uv/) и `make`.

1. Клонируйте репозиторий и перейдите в директорию проекта:

   ```bash
   git clone [https://github.com/atomic696/devops-engineer-from-scratch-project-313.git](https://github.com/atomic696/devops-engineer-from-scratch-project-313.git)
   cd devops-engineer-from-scratch-project-313
   ```

2. Соберите фронтенд и зависимости (`make build`) и запустите сервер (`make run`):

   ```bash
   make build
   DATABASE_URL="sqlite:///./dev.db" make run
   ```

   Приложение будет доступно по адресу `http://localhost:8080/`.

3. Проверка линтера и тестов:

   ```bash
   make lint
   make test
   ```

## Переменные окружения

- `DATABASE_URL` — строка подключения к БД (например, `sqlite:///./dev.db` локально или PostgreSQL URL в продакшене)
- `BASE_URL` — базовый публичный адрес сервиса для формирования коротких ссылок `/r/{short_name}`
- `SENTRY_DSN` — DSN проекта в Sentry для отслеживания ошибок

## Деплой

Приложение развёрнуто на Railway: https://devops-engineer-from-scratch-project-313-production-f422ebe6.up.railway.app

### Sentry

![Ошибка в Sentry](./sentry-error.png)