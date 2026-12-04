# ПУЛЬС — новости на слух (MVP 0.3)

Frontend: Svelte 5 + TypeScript + Vite. Nginx отдает собранный интерфейс и проксирует /api во временный DEV API (Python/FastAPI). БД пока не нужна.

## Документация

- [FUNCTIONALITY.md](FUNCTIONALITY.md) — актуальное функциональное описание, роли, ограничения, сценарии приемки и история.
- [API.md](API.md) — контракт временного API для согласования с разработчиком backend.
- [AGENTS.md](AGENTS.md) — правила сопровождения и актуализации документации.

## DEV: установка

```bash
cp .env.example .env
chmod 600 .env
# Edit BIND_IP, HOST_PORT, ADMIN_PASSWORD, USER_PASSWORD.
bash deploy.sh
```

Логины Admin и User; пароли задаются только локально. Слабые тестовые пароли допустимы исключительно в закрытом DEV. По умолчанию localhost:18510; проверьте порт через ss -ltn перед первым запуском. Не публикуйте DEV API в интернет. Нет ограничения попыток входа, корпоративной авторизации и HTTPS из коробки. При HTTPS установите COOKIE_SECURE=1; при необходимости задайте SESSION_SECRET длинным случайным значением.

## Переход с PHP MVP 0.2

Перед обновлением зафиксируйте SHA рабочей версии и сделайте резервную копию существующего volume. Например, из каталога проекта:

```bash
git rev-parse HEAD
docker compose -p work-web-news exec -T web tar -C /var/lib/news -czf - . > news-volume-backup.tar.gz
bash update_dev.sh
```

Порт, Compose-проект work-web-news, существующий .env и volume news_data сохраняются. PHP заменяется двумя сервисами: web (Nginx) и api (FastAPI), наружу публикуется только web. JSON-файлы news.json / sources.json совместимы по полям; API работает от www-data (UID 33 в Debian, как прежний PHP). При переходе требуется войти снова. Не запускайте старый PHP и новый API одновременно для работы с одним volume. Резервная копия может содержать рабочие данные: храните ее вне репозитория с ограниченным доступом. Команда tar выше рассчитана на работающий старый PHP-контейнер, а не новую версию.

Скрипт сначала собирает оба образа, проверяя Svelte/TypeScript и выполняя тесты Python API, затем запускает контейнеры и ожидает healthcheck. При ошибке сборки действующий контейнер не заменяется. Автоматический откат после неудачного запуска не реализован.

```bash
docker compose -p work-web-news ps
docker compose -p work-web-news logs --tail=100 web api
docker compose -p work-web-news down
```

Не используйте down -v при обычном обновлении. Healthcheck проверяет доступность API, но не весь функционал.

## Локальная разработка (без Docker)

В одном терминале:

```bash
cd backend
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
export NEWS_DATA_DIR="$(pwd)/dev-data"
export ADMIN_PASSWORD="your-dev-admin-password"
export USER_PASSWORD="your-dev-user-password"
uvicorn main:app --reload
```

В другом:

```bash
cd frontend
npm install
npm run dev
npm run check
npm run build
```

Vite проксирует /api на localhost:8000. Для тестов API: в backend установить httpx и выполнить python -m unittest -v test_api. Зависимости пока описаны диапазонами; lockfile frontend следует зафиксировать после первой успешной установки.

## Интеграция

Все HTTP-запросы frontend сосредоточены в frontend/src/services/api.ts. Согласуйте контракт [API.md](API.md) с разработчиком backend. При переходе к реальному сервису заменяется временный API и маршрут прокси Nginx, а при необходимости адаптер frontend. Реальные парсер, озвучка, БД и производственная авторизация в этом репозитории пока не реализованы.
