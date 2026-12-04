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
    <div class="news-attribution modal-attribution"><span><strong>Источник:</strong> <SourceLink name={selected.source} url={selected.source_url}/></span><span><strong>Тематика:</strong> {selected.topic||'Не указана'}</span><span><strong>Автор:</strong> {selected.author||'Не указан'}</span></div>
    <p id="modal-text">{selected.text}</p>
    <button class="primary" on:click={()=>{if(selected)onListen(selected.id);close();}}>▶ Слушать новость</button>
  {/if}
</dialog>
