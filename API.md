# Контракт временного API (MVP 0.5)

Сервис предназначен для разработки и демонстрации frontend. Это предлагаемый контракт, не утвержденный API будущего backend. Все запросы идут на тот же origin через /api. JSON, UTF-8. Сессия в подписанной HttpOnly cookie puls_session, SameSite=Strict; Secure по настройке COOKIE_SECURE. Пароли, токены и секреты не передаются в клиентскую сборку.

## Сессия и роли

| Метод | Путь | Доступ | Запрос | Ответ |
|---|---|---|---|---|
| GET | /api/health | Все | — | {"status":"ok"} |
| GET | /api/session | Все | — | {"role":null или "Admin"/"User"/"ServerAdmin","user":Account|null,"csrf":"...","today":"YYYY-MM-DD"} |
| POST | /api/login | Все + CSRF | {"login":"Admin","password":"..."} | Сессия, новый csrf |
| POST | /api/logout | CSRF | {} | Сессия без роли, новый csrf |

Перед POST получить csrf из /api/session или ответа login/logout и передать заголовок X-CSRF-Token. Cookie отправляется браузером. Отсутствие роли: 401; недостаточно прав или неверный CSRF: 403. Неверный логин/пароль: 400. Сервер проверяет ID, enabled и версию учётной записи на каждом защищённом запросе. Изменения прав/статуса/пароля инвалидируют старые сессии. Полноценный отзыв украденной cookie при выходе и ограничение попыток входа пока отсутствуют.

## Новости

GET /api/news?date=YYYY-MM-DD&include_unpublished=false&sort=source. Доступ всех авторизованных ролей. Параметр include_unpublished=true разрешен Admin и ServerAdmin. Дата по умолчанию — сегодня в NEWS_TIMEZONE. Некорректная дата заменяется сегодняшней. Ответ:

```json
{
  "date": "2026-01-01",
  "favorite_ids": [1],
  "items": [
    {
      "id": 1,
      "date": "2026-01-01",
      "title": "Заголовок",
      "source": "Канал",
      "source_id": 1,
      "topic": "Медицина",
      "author": "Автор статьи",
      "time": "12:00",
      "text": "Полный текст",
      "audio_url": null,
      "status": "published",
      "published_at": null
    }
  ]
}
```

audio_url — null или ссылка на аудио, предпочтительно относительный same-origin URL. Снятые и несогласованные материалы не возвращаются в общей ленте. Защита доступа к самим файлам аудио должна обеспечиваться реальным backend. published_at — ISO 8601 UTC либо null для демоданных.

POST /api/news/{id}/status, Admin / ServerAdmin + CSRF:

```json
{"date":"2026-01-01","operation":"publish"}
```

operation: publish / withdraw. pending → published; published → withdrawn; withdrawn → published. Ответ {"item": News}. ID или дата не соответствуют записи — 404; неверный переход — 409; ошибки схемы — 422. Дата выпуска не меняется.

### Порядок выдачи и метаданные

Параметр sort: source (по умолчанию) или topic. Неизвестное значение — 422. В режиме source: позиция источника, позиция темы в его topics, позиция автора в его authors. В режиме topic: общий порядок тем (обход sources сверху вниз, объединение дублей по первому появлению), позиция источника, позиция автора. При совпадении ключей — дата, время и ID по убыванию. Ненастроенные значения после настроенных, по имени; пустые — последними на соответствующем уровне. Это сортировка, не фильтрация. Дата выпуска, статус и избранное не изменяются. source_id — ID канала, при отсутствии старый source сопоставляется по названию. topic и author могут быть null; фактические данные задаёт парсер. Демо-авторы помечены как демо.

## Источники

GET /api/sources — Admin / ServerAdmin, ответ {"items":[{"id":1,"name":"Канал","enabled":true,"priority":1,"topics":["Медицина","Наука"],"authors":["Автор 1","Автор 2"]}]}. Порядок массива источников задаёт priority (1 = выше всех). Порядок строк в topics/authors задаёт их приоритет внутри канала.

POST /api/sources/{id}/status — Admin / ServerAdmin + CSRF, тело {"enabled":false}, ответ {"item": Source}. Неизвестный ID — 404.

POST /api/sources/{id}/config — Admin / ServerAdmin + CSRF, тело {"topics":["Медицина","Наука"],"authors":["Автор 1","Автор 2"]}, ответ {"item":Source}. Сохраняет оба списка, не меняет статус или позицию источника. До 100 элементов длиной 1–120 символов; дубликаты без учёта регистра и крайних пробелов — 400, неизвестный ID — 404, ошибки схемы — 422.

POST /api/sources/order — Admin / ServerAdmin + CSRF, тело {"ids":[2,1,3]}, ответ {"items":[Source]}. Необходимо передать полный список текущих ID без дублей. Неполный/несовпадающий список — 409. Сервер пересчитывает priority и сохраняет порядок.

## Пользователи

Account = {"id":"uuid","login":"reader","role":"User","enabled":true,"created_at":"ISO 8601 UTC"}. Хеши паролей, версия сессии и секрет не возвращаются.

| Метод | Endpoint | Доступ | Тело / ответ |
|---|---|---|---|
| GET | /api/users | Admin, ServerAdmin | {"items":[Account]} |
| POST | /api/users | Admin, ServerAdmin + CSRF | {"login":"reader","role":"User","password":"..."} → {"item":Account} |
| POST | /api/users/{id} | Admin, ServerAdmin + CSRF | {"role":"User","enabled":true,"password":"..."} → {"item":Account}; пароль можно не передавать |

Логин 3–64 символа, новый пароль 12–256. Admin не может назначать или изменять ServerAdmin. Нельзя отключить себя или изменить свою роль, отключить/понизить последнего активного ServerAdmin/администратора. Ошибки: 400, 401, 403, 404, 409, 422.

## Избранное

GET /api/favorites?sort=source — все авторизованные; {"items":[News],"favorite_ids":[1,2]}. items — только сохранённые опубликованные материалы пользователя за все дни. favorite_ids может включать снятые с публикации записи (содержимое таких новостей не выдаётся).

POST /api/favorites/{news_id}?sort=source — все авторизованные + CSRF. Тело {"enabled":true} или {"enabled":false}. Возвращает тот же формат, что GET /api/favorites; параметр sort=source|topic применяется в обоих методах. Добавление возможно только для опубликованной новости; неизвестная/недоступная новость при добавлении — 404. Повторное добавление или удаление идемпотентно. Пользователь определяется по cookie, передавать user_id нельзя.

## Обновление сервера

GET /api/server/update — только ServerAdmin. POST /api/server/update — только ServerAdmin + CSRF, тело {}. Никакие команды, пути, ветки или URL не принимаются. Ответ:

```json
{"available":true,"state":"running","percent":60,"stage":"Сборка Svelte и Nginx","log":"...","started_at":"2026-01-01T00:00:00Z","finished_at":null,"components":[{"name":"Python API","status":"done"},{"name":"Svelte / Nginx","status":"running"}]}
```

state: idle/queued/running/success/failed. status компонента: pending/running/done/failed. При недоступном агенте POST — 503, при выполняющемся обновлении — 409. Хвост лога до 96 КБ. Процент этапный. Host-агент на Linux настроить по SERVER_UPDATE.md.

## Интеграционные границы

В production заменить временный JSON-адаптер, авторизацию и выдачу аудиофайлов; сохранить согласованную схему либо изменить frontend/src/services/api.ts и types.ts. Парсер и TTS выполняются вне frontend. CORS не требуется при same-origin proxy. На текущем этапе live-обновления между сессиями, прием новых материалов, редактирование и аналитика отсутствуют.
