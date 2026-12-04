<script lang="ts">
  import { onMount } from 'svelte';
  import Header from './components/Header.svelte';
  import Login from './components/Login.svelte';
  import NewsCard from './components/NewsCard.svelte';
  import NewsModal from './components/NewsModal.svelte';
  import SourcesTable from './components/SourcesTable.svelte';
  import { api, ApiError } from './services/api';
  import { createPlayer } from './stores/player';
  import { statusLabels } from './types';
  import type { Session, Page, News, Source, Reaction, Operation, NewsStatus } from './types';

  const player=createPlayer();
  const statuses:NewsStatus[]=['pending','published','withdrawn'];
  let session:Session|null=null, page:Page='feed', day='', items:News[]=[], sources:Source[]=[];
  let ready=false, loading=false, busy=false, error='', notice='', forbidden=false;
  let reactions:Record<number,Reaction|undefined>={}, revision=0;
  let modal:{open:(news:News)=>Promise<void>;close:()=>void}|undefined;
  let current:News|undefined, displayDay='';
  $: current=$player.items[$player.index];
  $: displayDay=day.split('-').reverse().join('.');
  function message(e:unknown){return e instanceof Error?e.message:'Не удалось выполнить запрос';}
  function routeFromUrl(){const p=new URLSearchParams(location.search);const value=p.get('page');return {page:(value==='manage'||value==='sources'?value:'feed') as Page, date:p.get('date')||session?.today||''};}
  function writeUrl(p:Page,d:string,replace=false){const url='?'+new URLSearchParams({page:p,date:d});if(location.search!==url){if(replace)history.replaceState(null,'',url);else history.pushState(null,'',url);}}
  async function load(p:Page,d:string,mode:'push'|'replace'|'none'='push',keepNotice=false){
    if(!session?.role)return;
    const seq=++revision;page=p;day=d;error='';if(!keepNotice)notice='';forbidden=session.role!=='Admin'&&p!=='feed';
    items=[];sources=[];reactions={};player.setQueue([]);modal?.close();
    if(mode!=='none')writeUrl(p,d,mode==='replace');
    if(forbidden){loading=false;return;}
    loading=true;
    try{
      if(p==='sources'){const data=await api.sources();if(seq===revision)sources=data.items;}
      else {const data=await api.news(d,p==='manage');if(seq!==revision)return;day=data.date;items=data.items;player.setQueue(items);if(day!==d)writeUrl(p,day,true);}
    }catch(e){if(seq===revision)await handleError(e);}
    finally{if(seq===revision)loading=false;}
  }
  async function handleError(e:unknown){
    error=message(e);
    if(e instanceof ApiError&&e.status===401){
      ++revision;player.setQueue([]);items=[];sources=[];loading=false;
      try{session=await api.session();}catch{session=null;}
      error='Сессия завершена. Войдите в систему повторно.';
    }
  }
  async function initialize(){
    ready=false;error='';
    try{session=await api.session();if(session.role){const r=routeFromUrl();await load(r.page,r.date,'replace');}}
    catch(e){error=message(e);}
    finally{ready=true;}
  }
  async function login(name:string,password:string){
    if(busy||!session)return;busy=true;error='';
    try{session=await api.login(name,password,session.csrf);await load('feed',session.today,'replace');}
    catch(e){error=message(e);if(e instanceof ApiError&&e.status===403){try{session=await api.session();}catch{session=null;}}}
    finally{busy=false;}
  }
  async function logout(){
    if(busy||!session)return;busy=true;
    try{session=await api.logout(session.csrf);++revision;player.setQueue([]);items=[];sources=[];modal?.close();error='';notice='';loading=false;forbidden=false;history.replaceState(null,'',location.pathname);}
    catch(e){await handleError(e);}
    finally{busy=false;}
  }
  function navigate(p:Page,d=day){if(!busy&&(p!==page||d!==day||error||forbidden))void load(p,d);}
  async function goToday(){
    if(busy)return;
    const p=page;
    try{session=await api.session();if(session.role)await load(p,session.today);else{player.setQueue([]);items=[];sources=[];}}
    catch(e){await handleError(e);}
  }
  function react(id:number,r:Reaction){reactions={...reactions,[id]:reactions[id]===r?undefined:r};}
  async function moderate(news:News,operation:Operation){
    if(busy||session?.role!=='Admin')return;busy=true;error='';
    const seq=revision;
    try{await api.moderate(news.id,news.date,operation,session.csrf);if(seq===revision){notice=operation==='publish'?'Новость опубликована.':'Новость снята с публикации.';await load('manage',day,'none',true);}}
    catch(e){if(seq===revision){if(e instanceof ApiError&&e.status===409){await load('manage',day,'none');error=message(e);}else await handleError(e);}}
    finally{busy=false;}
  }
  async function toggleSource(source:Source){
    if(busy||session?.role!=='Admin')return;busy=true;error='';
    const seq=revision;
    try{const result=await api.toggleSource(source.id,!source.enabled,session.csrf);if(seq===revision)sources=sources.map(s=>s.id===result.item.id?result.item:s);}
    catch(e){if(seq===revision)await handleError(e);}
    finally{busy=false;}
  }
  onMount(()=>{
    void initialize();
    const pop=()=>{if(session?.role){const r=routeFromUrl();void load(r.page,r.date,'none');}};
    const stop=()=>player.stop();
    window.addEventListener('popstate',pop);window.addEventListener('pagehide',stop);
    return()=>{++revision;window.removeEventListener('popstate',pop);window.removeEventListener('pagehide',stop);player.stop();};
  });
</script>
{#if !ready}
  <main class="login"><p role="status">Загрузка…</p></main>
{:else if !session}
  <main class="login"><section class="login-card"><h1>Сервис недоступен</h1><p role="alert" class="error">{error}</p><button class="primary" on:click={initialize}>Повторить</button></section></main>
{:else if !session.role}
  <Login {busy} {error} onLogin={login}/>
{:else}
  <Header role={session.role} {page} {day} today={session.today} player={$player}
    onNavigate={navigate} onToday={goToday} onLogout={logout} onToggle={player.toggle} onMove={player.move} onSpeed={player.speed} onOpen={n=>{void modal?.open(n);}}/>
  <main class="content">
    <p class="eyebrow">{page==='feed'?'ВАШ ИНФОРМАЦИОННЫЙ ПОТОК':'АДМИНИСТРИРОВАНИЕ'}</p>
    <h1>{page==='feed'?'Новости':page==='manage'?'Управление новостями':'Источники'}</h1>
    <p class="muted">{page==='sources'?'Управление доступностью источников для будущего парсера':displayDay+' · '+(page==='manage'?'Проверка, согласование и публикация':'Демонстрационная лента · озвучка браузером')}</p>
    {#if notice}<p class="notice" role="status">{notice}</p>{/if}
    {#if error}<p class="error" role="alert">{error} <button on:click={()=>load(page,day,'none')}>Обновить</button></p>{/if}
    {#if forbidden}<section class="empty-state"><h2>Доступ запрещён</h2><button on:click={()=>navigate('feed')}>Вернуться в новости</button></section>
    {:else if loading}<p role="status" class="empty-state">Загрузка…</p>
    {:else if page==='sources'}
      <SourcesTable {sources} {busy} onToggle={toggleSource}/>
    {:else}
      {#if page==='manage'}
        <div class="summary" aria-label="Статусы за выбранный день">{#each statuses as status}<span class="news-status {status}">{statusLabels[status]}: {items.filter(n=>n.status===status).length}</span>{/each}</div>
      {/if}
      <div class="list-heading"><span>{page==='manage'?'Все материалы за день':'Опубликованные новости'}</span><span>{items.length} материалов</span></div>
      {#if !items.length&&!error}
        <section class="empty-state"><h2>Нет новостей за выбранную дату</h2><p class="muted">Выберите другой день в календаре.</p><button on:click={goToday}>Перейти к сегодняшнему дню</button></section>
      {/if}
      <div id="feed">{#each items as news (news.id)}
        <NewsCard {news} manage={page==='manage'} current={current?.id===news.id} playing={$player.playing}
          reaction={reactions[news.id]} {busy} onOpen={n=>{void modal?.open(n);}} onListen={player.listen} onReact={react} onModerate={moderate}/>
      {/each}</div>
    {/if}
  </main>
{/if}
<NewsModal bind:this={modal} onListen={player.listen}/>
