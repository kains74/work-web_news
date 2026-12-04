export type Role = 'Admin' | 'User' | 'ServerAdmin';
export type Page = 'feed' | 'manage' | 'sources' | 'favorites' | 'users' | 'server';
export type NewsStatus = 'pending' | 'published' | 'withdrawn';
export type NewsSort = 'source' | 'topic';
export type Reaction = 'like' | 'dislike';
export type Operation = 'publish' | 'withdraw';
export interface Account { id: string; login: string; role: Role; enabled: boolean; created_at: string }
export interface Session { role: Role | null; user: Account | null; csrf: string; today: string }
export interface UserCreate { login: string; role: Role; password: string }
export interface UserEdit { role: Role; enabled: boolean; password?: string }
export interface FavoriteResult { items: News[]; favorite_ids: number[] }
export interface UpdateStatus {
  available: boolean; state: 'idle'|'queued'|'running'|'success'|'failed';
  percent: number; stage: string; log: string; started_at: string|null; finished_at: string|null;
  components: {name:string;status:'pending'|'running'|'done'|'failed'}[];
}
export const roleLabels:Record<Role,string>={User:'Пользователь',Admin:'Администратор',ServerAdmin:'Администратор сервера'};
export interface News {
  id: number; date: string; title: string; source: string; time: string;
  source_id: number | null; source_url: string | null; topic: string | null; author: string | null;
  source_key?: string | null; external_id?: string | null; original_url?: string | null;
  transcript_url?: string | null; source_published_on?: string | null; source_published_at?: string | null;
  text: string; audio_url: string | null; status: NewsStatus; published_at: string | null;
}
export interface Source { id: number; name: string; url: string | null; key?: string | null; kind?: string | null; page_url?: string | null; details: string; enabled: boolean; priority: number; topics: string[]; authors: string[] }
export interface TopicPriorityResult { topics: string[] }
export interface SourcesResult { items: Source[]; topic_priorities: string[] }
export interface SourceConfig { name?: string; topics: string[]; authors: string[]; url?: string; details?: string }
export interface SourceCreate { name?: string; url: string; topics: string[]; authors: string[]; enabled: boolean; details: string }
export const statusLabels: Record<NewsStatus, string> = {
  pending: 'На согласовании', published: 'Опубликована', withdrawn: 'Снята с публикации'
};
