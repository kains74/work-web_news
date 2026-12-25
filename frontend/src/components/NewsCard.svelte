<script lang="ts">
  import type { News, Reaction, Operation } from '../types';
  import { statusLabels } from '../types';
  import SourceLink from './SourceLink.svelte';
  export let news:News;
  export let manage=false;
  export let current=false;
  export let playing=false;
  export let reaction:Reaction|undefined=undefined;
  export let busy=false;
  export let favorite=false;
  export let showDate=false;
  export let onFavorite:(news:News)=>void;
  export let onOpen:(news:News)=>void;
  export let onListen:(id:number)=>void;
  export let onReact:(id:number,reaction:Reaction)=>void;
  export let onModerate:(news:News,operation:Operation)=>void;
</script>
<article class="news" class:current>
  <div class="meta">
    <span class="source-heading"><span class="source-mark" aria-hidden="true">{(news.source||'Н').trim().slice(0,1).toUpperCase()}</span>
      {#if news.source_url&&news.source!==news.source_url}{news.source} · {/if}<SourceLink name={news.source} url={news.source_url}/>
    </span>
    <span class="topic-heading">{news.topic||'Без тематики'}</span>
    {#if manage}<span class="news-status {news.status}">{statusLabels[news.status]}</span>{:else}<button class="favorite-star" class:selected={favorite} disabled={busy} aria-label={favorite?'Убрать из избранного':'Добавить в избранное'} aria-pressed={favorite} title={favorite?'Убрать из избранного':'Добавить в избранное'} on:click={()=>onFavorite(news)}>{favorite?'★':'☆'}</button>{/if}
  </div>
  <button class="headline" on:click={()=>onOpen(news)}>{news.title}</button>
  <button class="excerpt" on:click={()=>onOpen(news)}>{news.text}</button>
  <div class="news-footer"><div class="actions">
    <button class="listen" on:click={()=>onListen(news.id)}>{current&&playing?'Ⅱ Пауза':'▶ Слушать'}</button>
    {#if manage}
      {#if news.status==='published'}<button class="withdraw-button" disabled={busy} on:click={()=>onModerate(news,'withdraw')}>Снять с публикации</button>
      {:else}<button class="primary" disabled={busy} on:click={()=>onModerate(news,'publish')}>{news.status==='pending'?'Согласовать и опубликовать':'Опубликовать повторно'}</button>{/if}
    {:else}
      <button class="reaction" aria-label="Нравится" aria-pressed={reaction==='like'} on:click={()=>onReact(news.id,'like')}>♡ Нравится</button>
      <button class="reaction" aria-label="Не нравится" aria-pressed={reaction==='dislike'} on:click={()=>onReact(news.id,'dislike')}>− Не нравится</button>
    {/if}
  </div>
    <div class="news-attribution" aria-label="Источник, тематика и автор">
      <span>{#if showDate}{news.date.split('-').reverse().join('.')} · {/if}{news.time}</span>
      <span><strong>Автор:</strong> {news.author||'Не указан'}</span>
    </div>
  </div>
</article>

