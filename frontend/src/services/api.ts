import type { Session, News, Source, Operation, Account, UserCreate, UserEdit, FavoriteResult, UpdateStatus, NewsSort, SourceConfig, SourceCreate, SourcesResult, TopicPriorityResult } from '../types';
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
  news: (date: string, all: boolean, sort: NewsSort = 'source') => request<{date: string; items: News[]; favorite_ids: number[]}>('/news?' + new URLSearchParams({date, include_unpublished: String(all), sort})),
  sources: () => request<SourcesResult>('/sources'),
  reorderTopics: (topics:string[],csrf:string) => request<TopicPriorityResult>('/topics/order',{topics},csrf),
  createSource: (body:SourceCreate, csrf:string) => request<{item:Source;items:Source[]}>('/sources',body,csrf),
  moderate: (id: number, date: string, operation: Operation, csrf: string) => request<{item: News}>('/news/' + id + '/status', {date, operation}, csrf),
  toggleSource: (id: number, enabled: boolean, csrf: string, details?: string) => request<{item: Source}>('/sources/' + id + '/status', {enabled, ...(details === undefined ? {} : {details})}, csrf),
  configureSource: (id:number, body:SourceConfig, csrf:string) => request<{item:Source}>('/sources/'+id+'/config',body,csrf),
  reorderSources: (ids:number[], csrf:string) => request<{items:Source[]}>('/sources/order',{ids},csrf),
  users: () => request<{items:Account[]}>('/users'),
  createUser: (body:UserCreate, csrf:string) => request<{item:Account}>('/users',body,csrf),
  editUser: (id:string, body:UserEdit, csrf:string) => request<{item:Account}>('/users/'+encodeURIComponent(id),body,csrf),
  favorites: (sort:NewsSort='source') => request<FavoriteResult>('/favorites?'+new URLSearchParams({sort})),
  favorite: (id:number, enabled:boolean, csrf:string, sort:NewsSort='source') => request<FavoriteResult>('/favorites/'+id+'?'+new URLSearchParams({sort}),{enabled},csrf),
  updateStatus: () => request<UpdateStatus>('/server/update'),
  startUpdate: (csrf:string) => request<UpdateStatus>('/server/update',{},csrf)
};
