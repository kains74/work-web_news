<script lang="ts">
  import type { Source, SourceConfig } from '../types';
  import OrderedLabels from './OrderedLabels.svelte';
  export let sources:Source[]=[];
  export let busy=false;
  export let onToggle:(source:Source)=>void;
  export let onReorder:(ids:number[])=>Promise<boolean>;
  export let onConfigure:(id:number,body:SourceConfig)=>Promise<boolean>;
  let editing:Source|null=null, topics:string[]=[], authors:string[]=[];
  let globalTopics:string[]=[];
  function collectTopics(rows:Source[]){
    const seen=new Set<string>();const list:string[]=[];
    for(const row of rows)for(const topic of row.topics){const key=topic.trim().toLowerCase();if(!seen.has(key)){seen.add(key);list.push(topic);}}
    return list;
  }
  $: globalTopics=collectTopics(sources);
  function open(source:Source){editing=source;topics=[...source.topics];authors=[...source.authors];}
  async function save(){if(editing&&await onConfigure(editing.id,{topics,authors}))editing=null;}
  function move(index:number,delta:number){
    const target=index+delta;if(target<0||target>=sources.length)return;
    const ids=sources.map(s=>s.id);[ids[index],ids[target]]=[ids[target],ids[index]];
    void onReorder(ids);
  }
</script>
<section class="admin-panel source-panel">
  <div class="panel-heading"><div><strong>Приоритеты источников</strong><small>Первый источник — самый приоритетный.</small></div></div>
  {#if editing}
    <form class="user-form source-edit" on:submit|preventDefault={save}>
      <h2>Настройка: {editing.name}</h2>
      <div class="source-fields">
        {#key editing.id}
          <OrderedLabels label="Тематики" values={topics} disabled={busy} onChange={v=>topics=v}/>
          <OrderedLabels label="Авторы" values={authors} disabled={busy} onChange={v=>authors=v}/>
        {/key}
      </div>
      <div class="actions"><button class="primary" type="submit" disabled={busy}>Сохранить</button><button type="button" disabled={busy} on:click={()=>editing=null}>Отмена</button></div>
    </form>
  {/if}
  <div class="source-table-wrap">
    <table class="source-table"><thead><tr><th>Приоритет</th><th>Источник / канал</th><th>Тематики</th><th>Авторы</th><th>Статус</th><th>Настройка</th></tr></thead>
    <tbody>{#each sources as source,i (source.id)}
      <tr>
        <td class="source-priority"><span class="mobile-label">Приоритет</span><strong>{source.priority}</strong><div class="priority-controls">
          <button type="button" disabled={busy||!!editing||i===0} aria-label={'Выше: '+source.name} title="Выше" on:click={()=>move(i,-1)}>↑</button>
          <button type="button" disabled={busy||!!editing||i===sources.length-1} aria-label={'Ниже: '+source.name} title="Ниже" on:click={()=>move(i,1)}>↓</button>
        </div></td>
        <td class="source-name"><span class="mobile-label">Источник / канал</span><strong>{source.name}</strong></td>
        <td><span class="mobile-label">Тематики</span><ol class="priority-preview">{#each source.topics as topic}<li>{topic}</li>{:else}<li class="muted">Не настроено</li>{/each}</ol></td>
        <td><span class="mobile-label">Авторы</span><ol class="priority-preview">{#each source.authors as author}<li>{author}</li>{:else}<li class="muted">Не настроено</li>{/each}</ol></td>
        <td><span class="mobile-label">Статус</span><button type="button" role="switch" aria-checked={source.enabled} class="switch" class:on={source.enabled} disabled={busy||!!editing} on:click={()=>onToggle(source)}>{source.enabled?'Включён':'Выключен'}</button></td>
        <td><button type="button" disabled={busy||!!editing} on:click={()=>open(source)}>Изменить</button></td>
      </tr>
    {:else}<tr><td colspan="6">Нет источников</td></tr>{/each}</tbody></table>
  </div>
  <div class="topic-overview"><strong>Общий порядок тематик для сортировки «По тематикам»</strong>
    <small>Формируется по порядку источников и их списков тем. Повторяющиеся темы объединяются.</small>
    <ol class="global-topics">{#each globalTopics as topic}<li>{topic}</li>{:else}<li class="muted">Тематики не настроены</li>{/each}</ol>
  </div>
  <p class="muted">Настройки применяются при следующей загрузке ленты. Отключение источника не скрывает уже опубликованные новости. Списки задают приоритет, а не фильтры.</p>
</section>
