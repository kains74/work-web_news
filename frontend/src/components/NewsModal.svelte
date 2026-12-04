<script lang="ts">
  import { tick } from 'svelte';
  import type { News } from '../types';
  import SourceLink from './SourceLink.svelte';
  export let onListen:(id:number)=>void;
  let dialog:HTMLDialogElement;
  let selected:News|null=null;
  export async function open(news:News){selected=news;await tick();if(selected===news&&!dialog.open)dialog.showModal();}
  export function close(){if(dialog?.open)dialog.close();selected=null;}
</script>
<dialog bind:this={dialog} aria-labelledby="modal-title" on:close={()=>selected=null}>
  {#if selected}
    <div class="modal-head"><span class="eyebrow">{selected.source}</span><button aria-label="Закрыть" on:click={close}>✕</button></div>
    <h2 id="modal-title">{selected.title}</h2>
    <div class="news-attribution modal-attribution"><span><strong>Источник:</strong> {#if selected.source_url&&selected.source!==selected.source_url}{selected.source} · {/if}<SourceLink name={selected.source} url={selected.source_url}/></span><span><strong>Тематика:</strong> {selected.topic||'Не указана'}</span><span><strong>Автор:</strong> {selected.author||'Не указан'}</span></div>
    {#if selected.source_published_on||selected.original_url}
      <div class="original-meta">
        {#if selected.source_published_on}<span>Дата публикации в источнике: {selected.source_published_on}</span>{/if}
        {#if selected.original_url}<SourceLink name="Ссылка на оригинал недоступна" url={selected.original_url} label="Открыть оригинал статьи ↗"/>{/if}
      </div>
    {/if}
    <p id="modal-text">{selected.text}</p>
    <button class="primary" on:click={()=>{if(selected)onListen(selected.id);close();}}>▶ Слушать новость</button>
  {/if}
</dialog>
