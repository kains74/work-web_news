<script lang="ts">
  import { onMount, tick } from 'svelte';
  import { api } from '../services/api';
  import type { UpdateStatus } from '../types';
  export let csrf:string;
  let status:UpdateStatus|null=null, error='', busy=false, polling=false, disposed=false, consoleEl:HTMLPreElement;
  const labels={idle:'Ожидание',queued:'В очереди',running:'Выполняется',success:'Завершено',failed:'Ошибка'};
  const componentLabels={pending:'Ожидает',running:'В работе',done:'Готово',failed:'Ошибка'};
  $: active=status?.state==='queued'||status?.state==='running';
  async function refresh(){
    if(polling||busy||disposed)return;
    polling=true;
    try{
      const next=await api.updateStatus();
      if(disposed)return;
      const follow=!consoleEl||consoleEl.scrollHeight-consoleEl.scrollTop-consoleEl.clientHeight<60;
      status=next;error='';await tick();if(follow&&consoleEl)consoleEl.scrollTop=consoleEl.scrollHeight;
    }catch(e){if(!disposed)error='Связь с сервером временно недоступна. Повторяем запрос… '+(e instanceof Error?e.message:'');}
    finally{polling=false;}
  }
  async function start(){
    if(busy||active||!status?.available)return;
    if(!window.confirm('Обновить весь портал из Git и пересобрать компоненты? Во время перезапуска сайт может быть временно недоступен.'))return;
    busy=true;error='';
    try{status=await api.startUpdate(csrf);}
    catch(e){error=e instanceof Error?e.message:'Не удалось запустить обновление';}
    finally{busy=false;void refresh();}
  }
  onMount(()=>{void refresh();const interval=window.setInterval(refresh,2000);return()=>{disposed=true;window.clearInterval(interval);};});
  function format(value:string|null|undefined){return value?new Date(value).toLocaleString('ru-RU'):'—';}
</script>
<section class="admin-panel update-panel">
  <div class="panel-heading"><div><strong>Обновление портала</strong><small>Git → Python API → Svelte / Nginx → Docker</small></div><button class="primary" disabled={!status?.available||!!active||busy} on:click={start}>↻ Обновить полностью</button></div>
  {#if status&&!status.available}<p class="update-warning">Агент обновления недоступен. Запустите штатный bash update_dev.sh на DEV-хосте: он автоматически проверит и настроит службу. При первой установке может потребоваться подтверждение sudo. Запуск из браузера пока отключён.</p>{/if}
  {#if error}<p class="error" role="alert">{error}</p>{/if}
  <div class="update-progress" aria-live="polite"><div class="panel-heading"><strong>{status?.stage||'Получение состояния…'}</strong><strong>{status?.percent??0}%</strong></div><progress max="100" value={status?.percent??0} aria-label="Прогресс этапов обновления"></progress><small>Процент отражает пройденные этапы, не время или объём загруженных данных. {status?labels[status.state]:''}</small></div>
  <div class="component-list">{#each status?.components||[] as component}<div class="component-row"><span>{component.name}</span><span class="component-state {component.status}">{componentLabels[component.status]}</span></div>{/each}</div>
  <div class="update-times"><span>Начало: {format(status?.started_at)}</span><span>Завершение: {format(status?.finished_at)}</span></div>
  <div class="console-head"><strong>Журнал обновления</strong><small>Обновление каждые 2 секунды</small></div>
  <pre class="update-console" bind:this={consoleEl} tabindex="0" aria-label="Журнал выполнения">{status?.log||'Ожидание вывода…'}</pre>
  <p class="muted">Доступен вывод только штатного скрипта. Произвольные команды, ввод в терминал и обновление ОС не поддерживаются. Журнал сохраняется при пересоздании контейнеров.</p>
</section>
