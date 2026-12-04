<script lang="ts">
  import { onMount } from 'svelte';
  import Header from './components/Header.svelte';
  import Login from './components/Login.svelte';
  import NewsCard from './components/NewsCard.svelte';
  import NewsModal from './components/NewsModal.svelte';
  import SourcesTable from './components/SourcesTable.svelte';
  import UsersPanel from './components/UsersPanel.svelte';
  import UpdatePanel from './components/UpdatePanel.svelte';
  import { api, ApiError } from './services/api';
  import { createPlayer } from './stores/player';
  import { statusLabels } from './types';
  import type { Session, Page, News, Source, Reaction, Operation, NewsStatus, Account, UserCreate, UserEdit, NewsSort, SourceConfig, SourceCreate } from './types';

  const player=createPlayer();
  let sortMode:NewsSort='source';
  let topicPriorities:string[]=[];
  const statuses:NewsStatus[]=['pending','published','withdrawn'];
  let session:Session|null=null, page:Page='feed', day='', items:News[]=[], sources:Source[]=[], users:Account[]=[], favoriteIds:number[]=[];
  let ready=false, loading=false, busy=false, error='', notice='', forbidden=false;
  let reactions:Record<number,Reaction|undefined>={}, revision=0;
  let modal:{open:(news:News)=>Promise<void>;close:()=>void}|undefined;
  let current:News|undefined, displayDay='';
  const pages:Page[]=['feed','favorites','manage','sources','users','server'];
  const headings:Record<Page,string>={feed:'Новости',favorites:'Избранное',manage:'Управление новостями',sources:'Источники',users:'Пользователи и права',server:'Обновление сервера'};
  function canAdmin(){return session?.role==='Admin'||session?.role==='ServerAdmin';}
  $: current=$player.items[$player.index];
  $: displayDay=day.split('-').reverse().join('.');
  function message(e:unknown){return e instanceof Error?e.message:'Не удалось выполнить запрос';}
  function routeFromUrl(){const p=new URLSearchParams(location.search);const value=p.get('page');return {page:(pages.includes(value as Page)?value:'feed') as Page, date:p.get('date')||session?.today||''};}
  function writeUrl(p:Page,d:string,replace=false){const url='?'+new URLSearchParams({page:p,date:d});if(location.search!==url){if(replace)history.replaceState(null,'',url);else history.pushState(null,'',url);}}
  async function load(p:Page,d:string,mode:'push'|'replace'|'none'='push',keepNotice=false){
    if(!session?.role)return;
    const seq=++revision;page=p;day=d;error='';if(!keepNotice)notice='';forbidden=p==='server'?session.role!=='ServerAdmin':(['manage','sources','users'].includes(p)&&!canAdmin());
    items=[];sources=[];topicPriorities=[];users=[];favoriteIds=[];reactions={};player.setQueue([]);modal?.close();
    if(mode!=='none')writeUrl(p,d,mode==='replace');
    if(forbidden){loading=false;return;}
    loading=true;
    try{
      if(p==='sources'){const data=await api.sources();if(seq===revision){sources=data.items;topicPriorities=data.topic_priorities;}}
      else if(p==='users'){const data=await api.users();if(seq===revision)users=data.items;}
      else if(p==='server'){/* UpdatePanel owns polling. */}
      else if(p==='favorites'){const data=await api.favorites(sortMode);if(seq===revision){items=data.items;favoriteIds=data.favorite_ids;player.setQueue(items);}}
      else {const data=await api.news(d,p==='manage',sortMode);if(seq!==revision)return;day=data.date;items=data.items;favoriteIds=data.favorite_ids;player.setQueue(items);if(day!==d)writeUrl(p,day,true);}
    }catch(e){if(seq===revision)await handleError(e);}
    finally{if(seq===revision)loading=false;}
  }
  async function handleError(e:unknown){
    error=message(e);
    if(e instanceof ApiError&&e.status===401){
      ++revision;player.reset();sortMode='source';items=[];sources=[];topicPriorities=[];users=[];favoriteIds=[];modal?.close();loading=false;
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
    try{session=await api.login(name,password,session.csrf);player.reset();sortMode='source';await load('feed',session.today,'replace');}
    catch(e){error=message(e);if(e instanceof ApiError&&e.status===403){try{session=await api.session();}catch{session=null;}}}
    finally{busy=false;}
  }
  async function logout(){
    if(busy||!session)return;busy=true;
    try{session=await api.logout(session.csrf);++revision;player.reset();sortMode='source';items=[];sources=[];topicPriorities=[];users=[];favoriteIds=[];modal?.close();error='';notice='';loading=false;forbidden=false;history.replaceState(null,'',location.pathname);}
    catch(e){await handleError(e);}
    finally{busy=false;}
  }
  function navigate(p:Page,d=day){if(!busy&&(p!==page||d!==day||error||forbidden))void load(p,d);}
  async function goToday(){
    if(busy)return;
    const p=page;
    try{session=await api.session();if(session.role)await load(p,session.today);else{player.reset();items=[];sources=[];topicPriorities=[];}}
    catch(e){await handleError(e);}
  }
  async function changeSort(mode:NewsSort){
    if(mode===sortMode||busy||loading||!session?.role)return;
    if(page!=='feed'&&page!=='manage'&&page!=='favorites')return;
    const seq=revision;busy=true;error='';
    try{
      const data=page==='favorites'?await api.favorites(mode):await api.news(day,page==='manage',mode);
      if(seq!==revision)return;
      sortMode=mode;items=data.items;favoriteIds=data.favorite_ids;
      if($player.playing||$player.paused)player.syncQueue(items);else player.setQueue(items);
    }catch(e){if(seq===revision)await handleError(e);}
    finally{busy=false;}
  }
  function react(id:number,r:Reaction){reactions={...reactions,[id]:reactions[id]===r?undefined:r};}
  async function moderate(news:News,operation:Operation){
    if(busy||!session||!canAdmin())return;busy=true;error='';
    const seq=revision;
    try{await api.moderate(news.id,news.date,operation,session.csrf);if(seq===revision){notice=operation==='publish'?'Новость опубликована.':'Новость снята с публикации.';await load('manage',day,'none',true);}}
    catch(e){if(seq===revision){if(e instanceof ApiError&&e.status===409){await load('manage',day,'none');error=message(e);}else await handleError(e);}}
    finally{busy=false;}
  }
  async function toggleSource(source:Source,details?:string){
    if(busy||!session||!canAdmin())return false;
    busy=true;error='';notice='';const seq=revision;
    try{
      const result=await api.toggleSource(source.id,!source.enabled,session.csrf,details);
      if(seq!==revision)return false;
      sources=sources.map(s=>s.id===result.item.id?result.item:s);
      notice=result.item.enabled?'Источник включён.':'Источник отключён. Причина сохранена.';
      return true;
    }catch(e){if(seq===revision)await handleError(e);return false;}
    finally{busy=false;}
  }
  async function createSource(body:SourceCreate){
    if(busy||!session||!canAdmin())return false;
    busy=true;error='';notice='';const seq=revision;
    try{
      const result=await api.createSource(body,session.csrf);
      if(seq!==revision)return false;
      sources=result.items;notice='Источник добавлен. Приоритет: '+result.item.priority+'.';return true;
    }catch(e){if(seq===revision)await handleError(e);return false;}
    finally{busy=false;}
  }
  async function configureSource(id:number,body:SourceConfig){
    if(busy||!session||!canAdmin())return false;
    busy=true;error='';notice='';const seq=revision;
    try{
      const result=await api.configureSource(id,body,session.csrf);
      if(seq!==revision)return false;
      sources=sources.map(s=>s.id===id?result.item:s);notice='Настройки источника сохранены.';return true;
    }catch(e){if(seq===revision)await handleError(e);return false;}
    finally{busy=false;}
  }
  async function saveTopicPriorities(topics:string[]){
    if(busy||!session||!canAdmin()||page!=='sources')return false;
    busy=true;error='';notice='';const seq=revision;
    try{
      const result=await api.reorderTopics(topics,session.csrf);
      if(seq!==revision)return false;
      topicPriorities=result.topics;notice='Общий порядок тематик сохранён.';return true;
    }catch(e){if(seq===revision)await handleError(e);return false;}
    finally{busy=false;}
  }
  async function reorderSources(ids:number[]){
    if(busy||!session||!canAdmin())return false;
    busy=true;error='';notice='';const seq=revision;
    try{
      const result=await api.reorderSources(ids,session.csrf);
      if(seq!==revision)return false;
      sources=result.items;notice='Порядок источников сохранён.';return true;
    }catch(e){if(seq===revision)await handleError(e);return false;}
    finally{busy=false;}
  }
  async function favorite(news:News){
    if(busy||!session?.role)return;
    busy=true;error='';
    const seq=revision;
    try{
      const data=await api.favorite(news.id,!favoriteIds.includes(news.id),session.csrf,sortMode);
      if(seq===revision){
        favoriteIds=data.favorite_ids;
        if(page==='favorites'){items=data.items;player.syncQueue(items);modal?.close();}
      }
    }catch(e){if(seq===revision)await handleError(e);}
    finally{busy=false;}
  }
  async function createUser(body:UserCreate){
    if(busy||!session||!canAdmin())return false;
    busy=true;error='';notice='';
    try{await api.createUser(body,session.csrf);users=(await api.users()).items;notice='Пользователь создан.';return true;}
    catch(e){await handleError(e);return false;}
    finally{busy=false;}
  }
  async function editUser(id:string,body:UserEdit){
    if(busy||!session||!canAdmin())return false;
    busy=true;error='';notice='';
    try{await api.editUser(id,body,session.csrf);users=(await api.users()).items;notice='Изменения сохранены.';return true;}
    catch(e){await handleError(e);return false;}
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
  <Header role={session.role} login={session.user?.login||session.role} {page} {day} today={session.today} player={$player}
    onNavigate={navigate} onToday={goToday} onLogout={logout} onToggle={player.toggle} onMove={player.move} onSpeed={player.speed} onOpen={n=>{void modal?.open(n);}}/>
  <main class="content" class:sources-content={page==='sources'}>
    <p class="eyebrow">{page==='feed'||page==='favorites'?'ВАШ ИНФОРМАЦИОННЫЙ ПОТОК':'АДМИНИСТРИРОВАНИЕ'}</p>
    <h1>{headings[page]}</h1>
    <p class="muted">{page==='sources'?'Управление каналами, тематиками, авторами и приоритетами':page==='users'?'Учётные записи, роли и доступ':page==='server'?'Штатное обновление приложения на DEV-хосте':page==='favorites'?'Ваши сохранённые опубликованные новости за все дни':displayDay+' · '+(page==='manage'?'Проверка, согласование и публикация':'Демонстрационная лента · озвучка браузером')}</p>
    {#if notice}<p class="notice" role="status">{notice}</p>{/if}
    {#if error}<p class="error" role="alert">{error} <button on:click={()=>load(page,day,'none')}>Обновить</button></p>{/if}
    {#if forbidden}<section class="empty-state"><h2>Доступ запрещён</h2><button on:click={()=>navigate('feed')}>Вернуться в новости</button></section>
    {:else if loading}<p role="status" class="empty-state">Загрузка…</p>
    {:else if page==='sources'}
      <SourcesTable {sources} {topicPriorities} {busy} onSaveTopics={saveTopicPriorities} onCreate={createSource} onToggle={toggleSource} onConfigure={configureSource} onReorder={reorderSources}/>
    {:else if page==='users'&&session.user}
      <UsersPanel {users} actor={session.user} {busy} onCreate={createUser} onEdit={editUser}/>
    {:else if page==='server'}
      <UpdatePanel csrf={session.csrf}/>
    {:else}
      {#if page==='manage'}
        <div class="summary" aria-label="Статусы за выбранный день">{#each statuses as status}<span class="news-status {status}">{statusLabels[status]}: {items.filter(n=>n.status===status).length}</span>{/each}</div>
      {/if}
      <div class="news-sort"><span>Сортировка</span><div class="sort-buttons" role="group" aria-label="Сортировка новостей">
        <button type="button" aria-pressed={sortMode==='source'} disabled={busy||loading} on:click={()=>changeSort('source')}>По источникам</button>
        <button type="button" aria-pressed={sortMode==='topic'} disabled={busy||loading} on:click={()=>changeSort('topic')}>По тематикам</button>
      </div></div>
      <div class="list-heading"><span>{page==='manage'?'Все материалы за день':page==='favorites'?'Сохранённые новости':'Опубликованные новости'}</span><span>{items.length} материалов</span></div>
      {#if !items.length&&!error}
        {#if page==='favorites'}
          <section class="empty-state"><h2>Избранное пока пусто</h2><p class="muted">Нажмите звёздочку возле новости, чтобы сохранить её в своём плейлисте.</p><button on:click={()=>navigate('feed')}>Перейти к новостям</button></section>
        {:else}
          <section class="empty-state"><h2>Нет новостей за выбранную дату</h2><p class="muted">Выберите другой день в календаре.</p><button on:click={goToday}>Перейти к сегодняшнему дню</button></section>
        {/if}
      {/if}
      <div id="feed">{#each items as news (news.id)}
        <NewsCard {news} manage={page==='manage'} current={current?.id===news.id} playing={$player.playing}
          reaction={reactions[news.id]} favorite={favoriteIds.includes(news.id)} showDate={page==='favorites'} {busy} onFavorite={favorite} onOpen={n=>{void modal?.open(n);}} onListen={player.listen} onReact={react} onModerate={moderate}/>
      {/each}</div>
    {/if}
  </main>
{/if}
<NewsModal bind:this={modal} onListen={player.listen}/>
