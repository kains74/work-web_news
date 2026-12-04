# ПУЛЬС — новости на слух (MVP 0.5.1)

Frontend: Svelte 5 + TypeScript + Vite. Nginx отдает собранный интерфейс и проксирует /api во временный DEV API (Python/FastAPI). БД пока не нужна.

## Документация

- [FUNCTIONALITY.md](FUNCTIONALITY.md) — актуальное функциональное описание, роли, ограничения, сценарии приемки и история.
- [API.md](API.md) — контракт временного API для согласования с разработчиком backend.
- [AGENTS.md](AGENTS.md) — правила сопровождения и актуализации документации.
- [SERVER_UPDATE.md](SERVER_UPDATE.md) — настройка обновления через веб и ограничения безопасности.

## DEV: установка

```bash
cp .env.example .env
chmod 600 .env
# Edit BIND_IP, HOST_PORT, ADMIN_PASSWORD, USER_PASSWORD.
bash deploy.sh
```

Стартовые учётные записи Admin и User создаются из локального .env. Для роли ServerAdmin дополнительно задать SERVER_ADMIN_PASSWORD (минимум 12 символов). После создания пользователи и хеши сохраняются в volume; пароли меняются через раздел пользователей, а не редактированием .env. Слабые тестовые пароли допустимы исключительно в закрытом DEV. По умолчанию localhost:18510; проверьте порт через ss -ltn перед первым запуском. Не публикуйте DEV API в интернет. Нет ограничения попыток входа, корпоративной авторизации и HTTPS из коробки. При HTTPS установите COOKIE_SECURE=1; при необходимости задайте SESSION_SECRET длинным случайным значением; при пустом значении автоматически создаётся постоянный ключ в volume.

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

## Переход с MVP 0.3 на 0.4

Сохраните резервную копию существующего volume (в версии 0.3 он смонтирован в api). Затем выполните:

```bash
# Add SERVER_ADMIN_PASSWORD in .env if it is not present.
# Keep the existing ADMIN_PASSWORD and USER_PASSWORD.
bash update_dev.sh
```

Доступ ServerAdmin появляется при первом обращении к реестру с заданным начальным паролем. Начиная с MVP 0.4.2, отдельная установка агента не требуется: обычный bash update_dev.sh проверяет и настраивает службу systemd, при необходимости запрашивая sudo в терминале. Пользователь развёртывания должен уже иметь доступ к Docker без sudo. После запуска проверяется доступность моста из API. Для намеренного запуска без агента используйте NEWS_SKIP_UPDATE_AGENT=1 bash update_dev.sh. Подробности: [SERVER_UPDATE.md](SERVER_UPDATE.md). После миграции потребуется повторный вход. Существующий volume не удалять.

## Настройка обновления из веб (MVP 0.4.2)

Из каталога проекта на DEV, под обычным пользователем с доступом к Docker:

```bash
bash update_dev.sh
```

При первой установке/миграции агента может понадобиться подтвердить sudo. Не запускать весь Git-процесс от root. Установщик не добавляет пользователя в Docker-группу и не меняет sudoers. Если проверка сервиса, прав, heartbeat или связи из API не проходит, скрипт выводит ошибку. Веб-обновление запускает штатный скрипт от пользователя развёртывания, не вызывает sudo и не меняет службы. Служба использует runner из checkout, поэтому обновления его кода вступают в силу при следующем запуске службы без отдельной установки.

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

Vite проксирует /api на localhost:8000. Для тестов API: в backend установить httpx и выполнить NEWS_DATA_DIR=$(mktemp -d) python -m unittest -v test_api. Версия svelte-check зафиксирована на 4.7.8; остальные зависимости пока заданы диапазонами. Lockfile frontend следует зафиксировать после первой успешной установки.

## Диагностика сборки frontend (MVP 0.4.1)

На DEV при первой сборке MVP 0.4 проверка svelte-check завершилась ошибкой «No Svelte configuration found in vite config» во всех восьми компонентах. Добавлен единый frontend/svelte.config.js с vitePreprocess, явно указанный в Vite и в команде npm run check. Версия svelte-check зафиксирована на 4.7.8 с поддержкой --config. Docker выводит версии установленных инструментов и отдельно выполняет проверку и компиляцию. Проверки не отключены.

Для получения исправления из Git выполнить из корня проекта:

```bash
bash update_dev.sh
```

При повторном сбое вывести отдельный журнал сборки frontend:

```bash
docker compose -p work-web-news --progress plain build web 2>&1 | tee /tmp/news-web-build.log
```

Сохранять полный текст ошибок проверки. Не отключать svelte-check и не удалять volume. Фактическую успешную сборку исправления необходимо подтвердить на DEV.

## Приоритеты и метаданные (MVP 0.5)

После штатного обновления старые JSON и Docker Volume сохраняются; удалять или пересоздавать их не требуется. В «Источниках» настройте порядок каналов, списки тематик и авторов; в ленте доступны два режима сортировки. Предварительный контракт полей source_id, topic, author и методов настройки описан в API.md. Фактический парсер должен передавать реальные канал, тему и автора; демоданные не заменяют эту интеграцию.

## Восстановление после PermissionError (MVP 0.5.1)

На DEV после web-обновления MVP 0.5 контейнер API циклически перезапускался с PermissionError: [Errno 13] Permission denied: '/srv/main.py'. Вероятная причина — права checkout под UMask=0027, перенесённые COPY в образ, при том что прежние тесты выполнялись от root. Исправление: root-владелец и 0644 для Python-файлов, 0755 для /srv, тесты от www-data, реальный запуск Uvicorn на временных данных в финальном образе. Также нормализованы права статических ресурсов Nginx и добавлен nginx -t.

Для восстановления недоступного портала из терминала на DEV:

```bash
bash update_dev.sh
docker compose -p work-web-news ps
```

Сохраняйте .env и существующий news_data. Не требуется chmod на хосте, запуск API от root или удаление тома. Ожидаемый результат: оба контейнера healthy, [smoke] Uvicorn and /api/health OK as www-data при сборке, [deploy] Portal and API health checks passed. При ошибке старта скрипт выводит последние логи контейнеров. Автоматический откат к предыдущим образам пока отсутствует; текущий hotfix не заменяет отдельную проверенную процедуру отката.

## Интеграция

Все HTTP-запросы frontend сосредоточены в frontend/src/services/api.ts. Согласуйте контракт [API.md](API.md) с разработчиком backend. При переходе к реальному сервису заменяется временный API и маршрут прокси Nginx, а при необходимости адаптер frontend. Реальные парсер, озвучка, БД и производственная авторизация в этом репозитории пока не реализованы.
