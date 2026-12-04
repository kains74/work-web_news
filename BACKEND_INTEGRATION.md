# Подготовка интеграции frontend «ПУЛЬС» и backend — 0003_screening

Основание: переданное владельцем проекта описание PostgreSQL, схема public, ревизия 0003_screening. Не подтверждены фактический DDL, индексы, NOT NULL, значения enum, реальные HTTP endpoints и реализация рабочих процессов. Ниже предложения; SQL, миграции Alembic и репозиторий разработчика не изменены. MVP 0.5.4 остаётся на локальном JSON. Не подключать frontend напрямую к PostgreSQL.

## 1. Сопоставление существующих полей

| PostgreSQL | Read-модель / frontend | Решение |
|---|---|---|
| sources.key TEXT PK | Source.key, News.source_key | Стабильный текстовый идентификатор; в локальном MVP остаётся nullable, локальный ID отдельно. После согласования API использовать key в операциях с источниками. Не формировать ключ из изменяемого URL. |
| sources.name | Source.name | Редактируемое название ресурса отдельно от page_url; изменение name не меняет key. Временный JSON хранит прежние имена/адреса как legacy_names; в PostgreSQL связь обеспечивается source_key, отдельная колонка алиасов не требуется для связанных материалов. |
| sources.kind | Source.kind | Тип источника; показывается при наличии. Значения, обязательность и правила создания согласовать. |
| sources.page_url | Source.page_url / url, News.source_url | URL ресурса, не URL отдельного материала. |
| materials.id BIGINT | News.id, favorite_ids | В реальном JSON API рекомендуется десятичная строка; JS number не представляет весь BIGINT точно. Переход ID в UI, плеере, избранном, URL и маршрутах выполнить одновременно после согласования. Сейчас локальные числовые ID не меняются. |
| materials.source_key | News.source_key | Точная связь с sources.key. |
| materials.external_id | News.external_id | ID материала у источника; не использовать как глобальный ID. UNIQUE (source_key, external_id) сохранить. |
| materials.title | News.title | Заголовок. |
| materials.original_url | News.original_url | Ссылка на конкретный оригинал, отдельна от page_url; открывается в новой вкладке, только HTTP(S). |
| materials.published_on | News.source_published_on | Исходная календарная дата публикации. Не автоматически дата выпуска портала. |
| materials.published_at | News.source_published_at | Исходный timestamp. Не путать с текущим News.published_at (редакционная публикация на портале). |
| materials.author | News.author | Автор, может отсутствовать. |
| materials.audio_url | News.audio_url | Готовая дорожка при наличии. Доступ, HTTP Range/seek и MIME обеспечить на backend. |
| materials.transcript_url | News.transcript_url | Значение сохранено в read-модели; содержание/назначение и доступ согласовать; интерфейс не скачивает автоматически. |
| material_originals.text | News.text | Полный извлечённый исходный текст, когда успешно получен; для новостной ленты может потребоваться отдельный редакционный текст. |
| material_screenings.* | В будущем административная диагностика | Машинный отбор/дедупликация отдельно от редакционной публикации. |
| collection_runs.* | В будущем статус и история парсера | Состояние сборов, счётчики, ошибки. |
| auth_users.id/login/role/active | Account.id/login/role/enabled | UUID — строка; active преобразуется в enabled. Согласовать значения ролей, включая ServerAdmin. created_at отсутствует в предоставленной auth_users; не выдумывать. |
| auth_users.password_hash и auth_sessions/auth_refresh_tokens/auth_login_limits | Серверная авторизация | Не выдавать hash и токены JS. Согласовать cookie/refresh/CSRF, отзыв сессий и ошибки. |

В текущем MVP добавлены совместимые поля и визуал оригинальной даты/ссылки/типа источника; реальные key/kind не генерируются и SQL-строки не импортируются. Существующее поле date — дата выпуска, time — время отображения; published_at — редакционное время на портале. Реальный API должен явно преобразовать данные, а не возвращать SQL-строки как готовые карточки.

## 2. Рекомендуемые изменения к следующей ревизии (предложения)

### P0 — необходимо для MVP

1. sources: enabled BOOLEAN NOT NULL DEFAULT true; priority INTEGER NOT NULL (положительный, порядок 1 — высший); details TEXT для причины/комментария; disabled_at TIMESTAMPTZ NULL и disabled_by UUID NULL FK auth_users.id (желательно). created_at/updated_at TIMESTAMPTZ полезны для аудита. Для существующих строк priority заполнить последовательно, только затем вводить NOT NULL. При enabled=false требовать непустую причину у новых отключений; обратное включение сохраняет причину. Упорядочивание атомарно, при параллельном редактировании предусмотреть версию/конфликт. Отключение запрещает будущие сборы, не удаляет ранее опубликованные материалы. Обновление URL или названия не меняет key. Согласовать уникальность page_url с kind: одинаковый URL может представлять разные способы сбора. Проверка URL и защита парсера от SSRF, редиректов на внутренние адреса, DNS rebinding, небезопасных протоколов; лимиты/таймауты.

2. Тематики и авторы:
- topics(id BIGINT PK, name TEXT, priority INTEGER) — единый справочник с глобальным порядком. Уникальность нормализованного имени. Это улучшает текущий производный порядок тем из источников; изменение правила требует согласования.
- source_topics(source_key TEXT FK sources.key, topic_id BIGINT FK topics.id, priority INTEGER, PK(source_key, topic_id)) — допустимые/приоритетные темы канала; порядок не является фильтром сам по себе.
- source_authors(source_key TEXT FK sources.key, author_name TEXT, priority INTEGER, PK(source_key, author_name)) — порядок авторов по источнику. Нормализовать пробелы/регистр отдельно, сохранить отображаемое имя; при необходимости aliases и справочник authors позже. materials.author сохраняется как оригинальное имя.
- material_topics(material_id BIGINT FK materials.id, topic_id BIGINT FK topics.id, is_primary BOOLEAN, PK(material_id, topic_id)) — если несколько тем. Для текущей карточки/сортировки ровно одна основная при наличии; частичный unique index на material_id WHERE is_primary. Если гарантируется одна тематика, проще отдельная ссылка topic_id (в portal-метаданных/материале по решению разработчика). Назначение темы не следует автоматически из списка источника. Неизвестные темы/авторы сортируются последними.

3. material_publications — отдельный редакционный слой, для MVP одна запись на материал:
material_id BIGINT PK FK materials.id; status TEXT (pending/published/withdrawn; rejected опционально), issue_date DATE, published_at TIMESTAMPTZ NULL, published_by UUID NULL FK auth_users.id, withdrawn_at TIMESTAMPTZ NULL, withdrawn_by UUID NULL FK auth_users.id, reason TEXT NULL, updated_at TIMESTAMPTZ. При необходимости approved_at/approved_by для отдельного согласования и publication_events для истории. Названия и переходы согласовать. issue_date — дата выпуска в согласованном часовом поясе, не дата исходной публикации. Публиковать только допущенные редактором материалы; не считать screening decision публикацией. Если требуется несколько выпусков одного материала, вместо PK material_id модель issues + issue_materials или отдельный publication_id; это не требуется текущему MVP. Запрос пользователя выдаёт только опубликованные материалы, выбранный день и сортировку; доступа к снятому/черновому аудио по прямому URL быть не должно.

4. user_favorites(user_id UUID FK auth_users.id, material_id BIGINT FK materials.id, created_at TIMESTAMPTZ, PK(user_id, material_id)). Идемпотентное добавление/удаление. Избранное остаётся при снятии публикации, но выдача его скрывает до повторной публикации. Пользователь определяется серверной сессией. Не переносить локальные ID в реальные без таблицы соответствий.

5. Роли и API: сохранить auth_*; договориться о User/Admin/ServerAdmin (либо однозначное отображение значений), запретить самостоятельное повышение прав, отключение последнего ServerAdmin, проверять active и актуальную роль при каждом защищённом запросе. Изменение пароля/прав и отключение отзывает действующие сессии/refresh; cookie HttpOnly/Secure/SameSite и CSRF, ограничение логина, согласованный срок жизни. Хост-обновление — отдельный авторизованный операционный сервис, не задача базы парсера.

### P1 — серверная озвучка и редакционный текст

6. material_editorial (material_id PK FK, summary TEXT, narration_text TEXT, created_at, updated_at, version) или согласованный эквивалент. Хранить исходный текст отдельно от сокращённого текста новости и текста для озвучки. Определить, что именно означает transcript_url и какой текст читает пользователь. При необходимости хранить версии/хеши генерации, модель и время. Не перезаписывать material_originals.text результатом суммаризации.

7. material_audio_jobs (material_id FK либо job_id PK для повторных генераций, status, queued_at, started_at, finished_at, attempts, error_message, voice/model, duration_seconds, text_sha256, audio_url). Согласовать enum этапов и повторы; материалы без готового аудио либо не публикуются, либо доступны только для чтения (решение бизнеса). materials.audio_url может оставаться ссылкой на актуальный результат. Публикация и подготовка аудио — разные состояния.

### P1 — аналитика

8. user_material_reactions(user_id, material_id, reaction TEXT CHECK like/dislike, updated_at, PK(user_id, material_id)). У пользователя одна актуальная оценка, возможность отменить и изменить. Не смешивать избранное и лайк.

9. material_playback_events(id UUID PK, user_id UUID FK, material_id BIGINT FK, playback_id UUID, event_type, occurred_at TIMESTAMPTZ, position_seconds, duration_seconds, client_event_id UUID UNIQUE). События start, progress, pause, resume, seek, skip, complete; валидировать диапазоны, дедуплицировать повторные запросы. Определить прослушивание, завершение и осознанный пропуск, отделить ошибку сети/выход из вкладки. Пропуск можно считать негативным сигналом рейтинга по согласованному правилу, не записывать как явный dislike. Рейтинг источников/авторов/тем и кандидат на вылет рассчитываются по агрегатам, минимальному числу просмотров и последовательности оценок; правила и окно 5–10 материалов согласовать. Сырые события хранить по согласованному сроку.

### P2 — эксплуатация и аудит

10. Для material_originals, material_screenings и новых job-таблиц: согласовать статусы, допустимые переходы, retry/lease (started_at, locked_until или эквивалент, next_retry_at), попытки, ошибки и идемпотентность; при параллельных воркерах атомарное взятие задачи (например FOR UPDATE SKIP LOCKED). Для collection_runs добавить started_at, тип запуска/планировщик, запрет параллельного сбора одного источника при необходимости. Экран мониторинга можно строить на collection_runs и статусах этапов без дублирования журналов. Не выдавать внутренние ошибки обычному пользователю.

11. Индексы под запросы (предварительно): materials(source_key, published_on DESC); collection_runs(source_key, created_at DESC); очередь по status/next_retry_at; material_publications(status, issue_date, published_at); user_favorites PK и индекс по material_id для обратной статистики; reactions/material_playback_events по material_id/occurred_at; auth_sessions(user_id), auth_sessions(expires_at). PK/UNIQUE уже дают индексы; проверить FK, реальные запросы, cardinality и EXPLAIN, не добавлять дублирующие индексы. Согласовать NOT NULL, CHECK, ON DELETE, ограничения длины, time zone и миграции на существующих данных. Не удалять исходные материалы с зависимыми публикациями/избранным без утверждённого retention.

## 3. Предварительная цепочка

sources → collection_runs / materials → material_originals → material_screenings → редакционный текст / классификация / TTS → material_publications → лента / избранное / реакции и статистика.

Это целевая схема взаимодействия, не утверждение о реализованных функциях. Сбор и отбор могут запускаться по расписанию и повторяться; только публикация открывает доступ читателям. Не использовать alembic_version как бизнес-таблицу.

## 4. Что согласовать с разработчиком перед переключением

- OpenAPI или примеры фактических HTTP-ответов/ошибок, URL, схема авторизации и cookies, включая CSRF и refresh. Frontend ходит к API через same-origin reverse proxy, не к БД. Сохранить host-агент изолированным.
- Значения sources.kind, generation key, неизменность key, ручное создание, URL-уникальность, обработка отключения и выборка для парсера.
- Семантика screening status/decision, связь matched_material_id, когда материал считается готовым. Кто назначает тематику, из какого текста формируется краткая новость, кто генерирует аудио, что содержит transcript_url.
- Дата выпуска, timezone (в DEV Asia/Yekaterinburg), исходные published_on/published_at, редакционное published_at. Утвердить правила на границе суток.
- API источников/приоритетов, модерации, пользователей, ленты, избранного; фильтры и серверная сортировка; id BIGINT как строка; pagination и полный playlist (не ограничивать очередь только первой страницей).
- Права доступа к текстам и медиа, права на использование полных текстов/озвучивания, ошибки, тестовые данные, сохранность данных и план миграции с временного JSON. Отдельно решить перенос реальных настроек/избранного с маппингом IDs, иначе демонстрационные записи не импортировать.

## 5. Границы выполненного изменения

Дополнение MVP 0.5.5: имя источника редактируется отдельно от URL; существующие связи JSON сохранены алиасами. Для реального API менять sources.name по неизменному sources.key; SQL-миграция для самого имени не требуется.

Изменения только в work-web_news: новые необязательные поля фронта, дополнительные поля read-модели JSON, отображение метаданных и оригинальной ссылки, тест API на синтетических данных, документация. Данные и роли локального MVP не изменяются намеренно; parser key/kind у демо остаются null. Реальный PostgreSQL, его DDL, Alembic, маршруты, авторизация и воркеры не подключены и не изменены. Полный Docker build и проверки DEV ещё требуются.
