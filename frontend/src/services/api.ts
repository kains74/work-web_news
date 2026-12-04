import type { Session, News, Source, Operation } from '../types';
export class ApiError extends Error {
  constructor(public status: number, message: string) { super(message); }
}
async function request<T>(path: string, body?: object, csrf?: string): Promise<T> {
  const response = await fetch('/api' + path, {
    credentials: 'same-origin', cache: 'no-store',
    method: body === undefined ? 'GET' : 'POST',
    headers: body === undefined ? {} : { 'Content-Type': 'application/json', 'X-CSRF-Token': csrf || '' },
    body: body === undefined ? undefined : JSON.stringify(body)
  });
  const value = await response.json().catch(() => null);
  if (!response.ok) throw new ApiError(response.status, typeof value?.detail === 'string' ? value.detail : 'Ошибка сервера (' + response.status + ')');
  if (value === null) throw new ApiError(502, 'Сервис вернул некорректный ответ');
  return value as T;
}
export const api = {
  session: () => request<Session>('/session'),
  login: (login: string, password: string, csrf: string) => request<Session>('/login', {login, password}, csrf),
  logout: (csrf: string) => request<Session>('/logout', {}, csrf),
  news: (date: string, all: boolean) => request<{date: string; items: News[]}>('/news?' + new URLSearchParams({date, include_unpublished: String(all)})),
  sources: () => request<{items: Source[]}>('/sources'),
  moderate: (id: number, date: string, operation: Operation, csrf: string) => request<{item: News}>('/news/' + id + '/status', {date, operation}, csrf),
  toggleSource: (id: number, enabled: boolean, csrf: string) => request<{item: Source}>('/sources/' + id + '/status', {enabled}, csrf)
};
