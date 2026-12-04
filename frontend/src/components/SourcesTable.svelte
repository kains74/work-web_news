<script lang="ts">
  import type { Source, SourceConfig, SourceCreate } from '../types';
  import OrderedLabels from './OrderedLabels.svelte';
  import SourceLink from './SourceLink.svelte';
  export let sources:Source[]=[];
  export let busy=false;
  export let onCreate:(body:SourceCreate)=>Promise<boolean>;
  export let onToggle:(source:Source,details?:string)=>Promise<boolean>;
  export let onReorder:(ids:number[])=>Promise<boolean>;
  export let onConfigure:(id:number,body:SourceConfig)=>Promise<boolean>;
  let editing:Source|null=null, creating=false, enabled=true, topics:string[]=[], authors:string[]=[], name='', url='', details='';
  let disabling:Source|null=null, disableReason='';
  $: formOpen=creating||!!editing||!!disabling;
  let globalTopics:string[]=[];
  function collectTopics(rows:Source[]){
    const seen=new Set<string>();const list:string[]=[];
    for(const row of rows)for(const topic of row.topics){const key=topic.trim().toLowerCase();if(!seen.has(key)){seen.add(key);list.push(topic);}}
    return list;
  }
  $: globalTopics=collectTopics(sources);
  function open(source:Source){
    creating=false;editing=source;enabled=source.enabled;topics=[...source.topics];authors=[...source.authors];
    name=source.name;url=source.url||'';details=source.details||'';
  }
  function beginCreate(){
    if(busy||formOpen)return;
    creating=true;editing=null;enabled=true;topics=[];authors=[];name='';url='';details='';
  }
  function cancelEdit(){creating=false;editing=null;}
  async function save(){
    if(busy||(!enabled&&!details.trim())||(!creating&&!name.trim()))return;
    const fields={topics,authors,url:url.trim(),details:details.trim(),...(name.trim()?{name:name.trim()}:{})};
    if(creating){
      if(!fields.url)return;
      if(await onCreate({...fields,enabled}))cancelEdit();
    }else if(editing&&await onConfigure(editing.id,fields))cancelEdit();
  }
  function toggle(source:Source){
    if(busy||formOpen)return;
    if(source.enabled){disabling=source;disableReason='';}
    else void onToggle(source);
  }
  async function confirmDisable(){
    if(disabling&&disableReason.trim()&&await onToggle(disabling,disableReason.trim())){
      disabling=null;disableReason='';
    }
  }
  function move(index:number,delta:number){
    const target=index+delta;if(target<0||target>=sources.length)return;
    const ids=sources.map(s=>s.id);[ids[index],ids[target]]=[ids[target],ids[index]];
    void onReorder(ids);
  }
</script>
<section class="admin-panel source-panel">
  <div class="panel-heading"><div><strong>Приоритеты источников</strong><small>Первый источник — самый приоритетный. Всего: {sources.length}</small></div><button class="primary" type="button" disabled={busy||formOpen} on:click={beginCreate}>+ Добавить источник</button></div>
  {#if creating||editing}
    <form class="user-form source-edit" on:submit|preventDefault={save}>
      <h2>{creating?'Новый источник':'Настройка: '+(editing?.name||'')}</h2>
      <label>Название источника<input type="text" maxlength="2048" bind:value={name} required={!creating} disabled={busy} placeholder="Например, Наука и жизнь"><small>{creating?'Если оставить пустым, названием станет URL.':'Изменение названия не меняет идентификатор и связь с новостями.'}</small></label>
      <label>URL ресурса<input type="url" maxlength="2048" placeholder="https://example.org/news" bind:value={url} required={creating} disabled={busy}><small>{creating?'Обязательный HTTP(S)-адрес сайта, канала или RSS-ленты.':'Ссылка на сайт, канал или RSS-ленту. Если адрес неизвестен, оставьте поле пустым.'}</small></label>
      {#if creating}
        <label class="check-row"><input type="checkbox" bind:checked={enabled} disabled={busy}> Источник включён</label>
        <small>Новый источник добавляется в конец списка. Его приоритет можно изменить стрелками после сохранения.</small>
      {/if}
      <label>Подробнее<textarea rows="3" maxlength="2000" bind:value={details} required={!enabled} disabled={busy} placeholder="Причина отключения источника"></textarea><small>{enabled?'Комментарий администратора (необязательно).':'Укажите причину, по которой источник отключён.'}</small></label>
      <div class="source-fields">
        {#key creating?'new':editing?.id}
          <OrderedLabels label="Тематики" values={topics} disabled={busy} onChange={v=>topics=v}/>
          <OrderedLabels label="Авторы" values={authors} disabled={busy} onChange={v=>authors=v}/>
        {/key}
      </div>
      <div class="actions"><button class="primary" type="submit" disabled={busy||(creating&&!url.trim())||(!creating&&!name.trim())||(!enabled&&!details.trim())}>{creating?'Добавить источник':'Сохранить'}</button><button type="button" disabled={busy} on:click={cancelEdit}>Отмена</button></div>
    </form>
  {/if}
  {#if disabling}
    <form class="user-form disable-source-form" on:submit|preventDefault={confirmDisable}>
      <h2>Отключение источника</h2>
      <p class="muted"><SourceLink name={disabling.name} url={disabling.url}/></p>
      <label>Подробнее — причина отключения<textarea rows="4" required maxlength="2000" bind:value={disableReason} disabled={busy} placeholder="Например: источник перестал публиковать актуальные новости"></textarea><small>{disableReason.length}/2000 символов. Причина обязательна.</small></label>
      <div class="actions"><button class="withdraw-button" type="submit" disabled={busy||!disableReason.trim()}>Отключить источник</button><button type="button" disabled={busy} on:click={()=>{disabling=null;disableReason='';}}>Отмена</button></div>
    </form>
  {/if}
  <div class="source-table-wrap">
    <table class="source-table"><thead><tr><th>Приоритет</th><th>Название / URL</th><th>Тематики</th><th>Авторы</th><th>Статус</th><th>Подробнее</th><th>Настройка</th></tr></thead>
    <tbody>{#each sources as source,i (source.id)}
      <tr>
        <td class="source-priority"><span class="mobile-label">Приоритет</span><strong>{source.priority}</strong><div class="priority-controls">
          <button type="button" disabled={busy||formOpen||i===0} aria-label={'Выше: '+source.name} title="Выше" on:click={()=>move(i,-1)}>↑</button>
          <button type="button" disabled={busy||formOpen||i===sources.length-1} aria-label={'Ниже: '+source.name} title="Ниже" on:click={()=>move(i,1)}>↓</button>
        </div></td>
        <td class="source-name"><span class="mobile-label">Название / URL</span>{#if source.url===source.name}<strong><SourceLink name={source.name} url={source.url}/></strong>{:else}<strong>{source.name}</strong><small class="source-legacy-name">{#if source.url}<SourceLink name={source.name} url={source.url}/>{:else}URL не задан{/if}</small>{/if}{#if source.kind}<small class="source-legacy-name">Тип: {source.kind}</small>{/if}</td>
        <td><span class="mobile-label">Тематики</span><ol class="priority-preview">{#each source.topics as topic}<li>{topic}</li>{:else}<li class="muted">Не настроено</li>{/each}</ol></td>
        <td><span class="mobile-label">Авторы</span><ol class="priority-preview">{#each source.authors as author}<li>{author}</li>{:else}<li class="muted">Не настроено</li>{/each}</ol></td>
        <td><span class="mobile-label">Статус</span><button type="button" role="switch" aria-checked={source.enabled} class="switch" class:on={source.enabled} disabled={busy||formOpen} on:click={()=>toggle(source)}>{source.enabled?'Включён':'Выключен'}</button></td>
        <td class="source-details"><span class="mobile-label">Подробнее</span>{#if source.details}<span class="source-details-text">{source.details}</span>{:else}<span class="muted">{source.enabled?'—':'Причина не указана'}</span>{/if}</td>
        <td><button type="button" disabled={busy||formOpen} on:click={()=>open(source)}>Изменить</button></td>
      </tr>
    {:else}<tr><td colspan="7">Нет источников</td></tr>{/each}</tbody></table>
  </div>
  <div class="topic-overview"><strong>Общий порядок тематик для сортировки «По тематикам»</strong>
    <small>Формируется по порядку источников и их списков тем. Повторяющиеся темы объединяются.</small>
    <ol class="global-topics">{#each globalTopics as topic}<li>{topic}</li>{:else}<li class="muted">Тематики не настроены</li>{/each}</ol>
  </div>
  <p class="muted">Настройки применяются при следующей загрузке ленты. Для отключения обязательна причина в поле «Подробнее». При повторном включении последняя причина сохраняется. Отключение источника не скрывает уже опубликованные новости. Списки задают приоритет, а не фильтры.</p>
</section>
