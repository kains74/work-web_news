# Контракт временного API (MVP 0.3)

Сервис предназначен для разработки и демонстрации frontend. Это предлагаемый контракт, не утвержденный API будущего backend. Все запросы идут на тот же origin через /api. JSON, UTF-8. Сессия в подписанной HttpOnly cookie puls_session, SameSite=Strict; Secure по настройке COOKIE_SECURE. Пароли, токены и секреты не передаются в клиентскую сборку.

## Сессия и роли

| Метод | Путь | Доступ | Запрос | Ответ |
|---|---|---|---|---|
| GET | /api/health | Все | — | {"status":"ok"} |
| GET | /api/session | Все | — | {"role":null или "Admin"/"User","csrf":"...","today":"YYYY-MM-DD"} |
| POST | /api/login | Все + CSRF | {"login":"Admin","password":"..."} | Сессия, новый csrf |
| POST | /api/logout | CSRF | {} | Сессия без роли, новый csrf |

Перед POST получить csrf из /api/session или ответа login/logout и передать заголовок X-CSRF-Token. Cookie отправляется браузером. Отсутствие роли: 401; недостаточно прав или неверный CSRF: 403. Неверный логин/пароль: 400. Подписанные cookie DEV не являются полноценной серверной системой отзыва сессий; заменить в production.

## Новости

GET /api/news?date=YYYY-MM-DD&include_unpublished=false. Доступ User и Admin. Параметр include_unpublished=true разрешен только Admin. Дата по умолчанию — сегодня в NEWS_TIMEZONE. Некорректная дата заменяется сегодняшней. Ответ:

```json
{
  "date": "2026-01-01",
  "items": [
    {
      "id": 1,
      "date": "2026-01-01",
      "title": "Заголовок",
      "source": "Источник",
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

POST /api/news/{id}/status, Admin + CSRF:

```json
{"date":"2026-01-01","operation":"publish"}
```

operation: publish / withdraw. pending → published; published → withdrawn; withdrawn → published. Ответ {"item": News}. ID или дата не соответствуют записи — 404; неверный переход — 409; ошибки схемы — 422. Дата выпуска не меняется.

## Источники

GET /api/sources — Admin, ответ {"items":[{"id":1,"name":"Технологии","enabled":true}]}.

POST /api/sources/{id}/status — Admin + CSRF, тело {"enabled":false}, ответ {"item": Source}. Неизвестный ID — 404.

## Интеграционные границы

В production заменить временный JSON-адаптер, авторизацию и выдачу аудиофайлов; сохранить согласованную схему либо изменить frontend/src/services/api.ts и types.ts. Парсер и TTS выполняются вне frontend. CORS не требуется при same-origin proxy. На текущем этапе live-обновления между сессиями, прием новых материалов, редактирование и аналитика отсутствуют.
