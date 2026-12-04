<script lang="ts">
  import type { Source } from '../types';
  export let sources:Source[]=[];
  export let busy=false;
  export let onToggle:(source:Source)=>void;
</script>
<section class="table-wrap"><table><thead><tr><th>Название</th><th>Статус</th></tr></thead><tbody>
{#each sources as source (source.id)}
  <tr><td>{source.name}</td><td><button role="switch" aria-checked={source.enabled} class="switch" class:on={source.enabled} disabled={busy} on:click={()=>onToggle(source)}>{source.enabled?'Включён':'Выключен'}</button></td></tr>
{:else}<tr><td colspan="2">Нет источников</td></tr>{/each}
</tbody></table></section>
