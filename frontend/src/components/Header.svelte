<script lang="ts">
  import type { Role, Page, News } from '../types';
  import { roleLabels } from '../types';
  import type { PlayerState } from '../stores/player';
  export let role: Role;
  export let login: string;
  let expanded=false;
  function nav(p:Page){expanded=false;onNavigate(p);}
  export let page: Page;
  export let day: string;
  export let today: string;
  export let player: PlayerState;
  export let onNavigate: (page: Page, date?: string) => void;
  export let onToday: () => void;
  export let onLogout: () => void;
  export let onToggle: () => void;
  export let onMove: (delta: number) => void;
  export let onSpeed: (speed: number) => void;
  export let onOpen: (news: News) => void;
  let draft = '';
  let current: News|undefined;
  $: draft = day;
  $: current = player.items[player.index];
  function chooseDate(){if(draft)onNavigate(page,draft);}
</script>
<header class="sticky">
  <div class="nav">
    <a class="brand" href="?page=feed&date={day}" on:click|preventDefault={()=>nav('feed')}><span class="logo">◉</span> ПУЛЬС</a>
    <button class="menu-toggle" aria-expanded={expanded} aria-controls="main-nav" on:click={()=>expanded=!expanded}>☰ <span>Меню</span></button>
    <nav id="main-nav" class:expanded aria-label="Разделы">
      <a class:active={page==='feed'} href="?page=feed&date={day}" on:click|preventDefault={()=>nav('feed')}>Новости</a>
      <a class:active={page==='favorites'} href="?page=favorites&date={day}" on:click|preventDefault={()=>nav('favorites')}>★ Избранное</a>
      {#if role!=='User'}
        <a class:active={page==='manage'} href="?page=manage&date={day}" on:click|preventDefault={()=>nav('manage')}><span class="nav-long">Управление новостями</span><span class="nav-short">Модерация</span></a>
        <a class:active={page==='sources'} href="?page=sources&date={day}" on:click|preventDefault={()=>nav('sources')}>Источники</a>
        <a class:active={page==='users'} href="?page=users&date={day}" on:click|preventDefault={()=>nav('users')}>Пользователи</a>
      {/if}
      {#if role==='ServerAdmin'}
        <a class:active={page==='server'} href="?page=server&date={day}" on:click|preventDefault={()=>nav('server')}>Обновление сервера</a>
      {/if}
    </nav>
    <span class="role" title={roleLabels[role]}>{login}</span>
    <form on:submit|preventDefault={onLogout}><button class="quiet" type="submit">Выйти</button></form>
  </div>
  {#if page==='feed'||page==='manage'||page==='favorites'}
  <div class="header-tools">
    <section class="player" aria-label="Аудиоплеер">
      <div class="controls">
        <button disabled={!current} aria-label="Предыдущая" on:click={()=>onMove(-1)}>⏮</button>
        <button disabled={!current} class="play" aria-label={player.playing?'Пауза':'Воспроизвести'} on:click={onToggle}>{player.playing?'Ⅱ':'▶'}</button>
        <button disabled={!current} aria-label="Следующая" on:click={()=>onMove(1)}>⏭</button>
      </div>
      <div class="now">
        <small>СЕЙЧАС В ПЛЕЕРЕ</small>
        <button disabled={!current} class="title-link" title={current?.title||''} on:click={()=>{if(current)onOpen(current);}}>{current?.title||'Нет новостей'}</button>
        <div class="timeline"><progress max="100" value={player.progress} aria-label="Прогресс"></progress><small>{player.status}</small></div>
      </div>
      <select aria-label="Скорость" disabled={!current} value={player.speed} on:change={e=>onSpeed(Number(e.currentTarget.value))}>
        <option value="1">1×</option><option value="1.25">1,25×</option><option value="1.5">1,5×</option><option value="2">2×</option>
      </select>
    </section>
    {#if page==='favorites'}
    <div class="favorites-label"><strong>★ Избранное</strong><small>За все дни</small></div>
    {:else}
    <form class="date-picker" on:submit|preventDefault={chooseDate}>
      <label for="news-date">Дата новостей</label>
      <div class="date-row"><input id="news-date" type="date" required bind:value={draft} on:change={chooseDate}><button type="submit">Показать</button></div>
      <a class="today-link" href="?page={page}&date={today}" on:click|preventDefault={onToday}>Сегодня</a>
    </form>
    {/if}
  </div>
  {/if}
</header>
