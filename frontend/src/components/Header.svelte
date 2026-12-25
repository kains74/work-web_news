<script lang="ts">
  import { onMount } from 'svelte';
  import type { Role, Page, News } from '../types';
  import { roleLabels } from '../types';
  import type { PlayerState } from '../stores/player';
  export let role: Role;
  export let login: string;
  const palettes = [
    {id:'pine', name:'Хвоя', color:'#25654f'},
    {id:'fjord', name:'Фьорд', color:'#41678a'},
    {id:'lavender', name:'Лаванда', color:'#73628a'},
    {id:'terracotta', name:'Терракота', color:'#965f4a'},
    {id:'olive', name:'Олива', color:'#686f42'},
    {id:'graphite', name:'Графит', color:'#475462'}
  ];
  let palette='pine', compact=false, appearanceOpen=false;
  function applyAppearance(){
    document.documentElement.dataset.palette=palette;
    document.documentElement.dataset.density=compact?'compact':'cards';
  }
  function setAppearance(next:string, dense:boolean){
    palette=next;compact=dense;applyAppearance();
    try { localStorage.setItem('puls.appearance.v1', JSON.stringify({palette,compact})); } catch { /* storage may be disabled */ }
  }
  onMount(()=>{
    try {
      const saved=JSON.parse(localStorage.getItem('puls.appearance.v1')||'null');
      if(saved&&palettes.some(p=>p.id===saved.palette))palette=saved.palette;
      compact=saved?.compact===true;
    } catch { /* keep defaults */ }
    applyAppearance();
  });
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
    <a class="brand" href="?page=feed&date={day}" on:click|preventDefault={()=>nav('feed')}><span class="logo" aria-hidden="true">⌁</span> ПУЛЬС</a>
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
    <details class="appearance-menu" bind:open={appearanceOpen}>
      <summary title="Оформление" aria-label="Оформление">◐ <span>Оформление</span></summary>
      <section class="appearance-panel" aria-label="Настройки оформления">
        <h2>Оформление</h2>
        <div class="palette-list" role="group" aria-label="Палитра">
          {#each palettes as option}
            <button type="button" class="palette-dot" style:--swatch={option.color} aria-label={option.name} title={option.name} aria-pressed={palette===option.id} on:click={()=>setAppearance(option.id,compact)}>{palette===option.id?'✓':''}</button>
          {/each}
        </div>
        <p>Палитра · <strong>{palettes.find(p=>p.id===palette)?.name}</strong></p>
        <div class="density-options" role="group" aria-label="Вид ленты">
          <button type="button" aria-pressed={!compact} on:click={()=>setAppearance(palette,false)}>Карточки</button>
          <button type="button" aria-pressed={compact} on:click={()=>setAppearance(palette,true)}>Компактно</button>
        </div>
        <button class="appearance-close" type="button" on:click={()=>appearanceOpen=false}>Закрыть</button>
      </section>
    </details>
    <form on:submit|preventDefault={onLogout}><button class="quiet" type="submit">Выйти</button></form>
  </div>
  {#if page==='feed'||page==='manage'||page==='favorites'}
  <div class="header-tools">
    <section class="player" aria-label="Аудиоплеер">
      <div class="player-art" aria-hidden="true"></div>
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
        <option value={1}>1×</option><option value={1.25}>1,25×</option><option value={1.5}>1,5×</option><option value={2}>2×</option>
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

