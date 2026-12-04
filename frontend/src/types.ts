export type Role = 'Admin' | 'User';
export type Page = 'feed' | 'manage' | 'sources';
export type NewsStatus = 'pending' | 'published' | 'withdrawn';
export type Reaction = 'like' | 'dislike';
export type Operation = 'publish' | 'withdraw';
export interface Session { role: Role | null; csrf: string; today: string }
export interface News {
  id: number; date: string; title: string; source: string; time: string;
  text: string; audio_url: string | null; status: NewsStatus; published_at: string | null;
}
export interface Source { id: number; name: string; enabled: boolean }
export const statusLabels: Record<NewsStatus, string> = {
  pending: 'На согласовании', published: 'Опубликована', withdrawn: 'Снята с публикации'
};
