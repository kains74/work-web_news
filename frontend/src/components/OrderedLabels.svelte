<script lang="ts">
  export let label: string;
  export let values: string[] = [];
  export let disabled=false;
  export let maxItems=100;
  export let suggestions:string[]=[];
  export let onChange:(values:string[])=>void;
  let draft='', error='';
  function add(raw=draft){
    if(disabled)return;
    const value=raw.trim();
    if(!value)return;
    if(values.length>=maxItems){error='Не более '+maxItems+' значений';return;}
    if(values.some(v=>v.trim().toLowerCase()===value.toLowerCase())){error='Такое значение уже есть';return;}
    if(value.length>120){error='Не более 120 символов';return;}
    onChange([...values,value]);draft='';error='';
  }
  function move(index:number,delta:number){
    const target=index+delta;if(target<0||target>=values.length)return;
    const next=[...values];[next[index],next[target]]=[next[target],next[index]];onChange(next);
  }
  function remove(index:number){onChange(values.filter((_,i)=>i!==index));error='';}
</script>
<section class="ordered-field">
  <h3>{label}</h3>
  <small>Порядок сверху вниз — от высокого приоритета к низкому.</small>
  <div class="ordered-add">
    <input aria-label={'Новое значение: '+label} maxlength="120" placeholder="Введите название" bind:value={draft} {disabled}
      on:keydown={e=>{if(e.key==='Enter'){e.preventDefault();add();}}}/>
    <button type="button" {disabled} on:click={()=>add()}>Добавить</button>
  </div>
  {#if suggestions.length}
    <div class="ordered-suggestions"><small>Добавить из тематик источников:</small><div class="topic-suggestion-buttons">
      {#each suggestions as suggestion (suggestion)}
        <button type="button" disabled={disabled||values.length>=maxItems} on:click={()=>add(suggestion)}>+ {suggestion}</button>
      {/each}
    </div></div>
  {/if}
  {#if error}<p class="error" role="alert">{error}</p>{/if}
  <ol class="ordered-values">
    {#each values as value,i (value)}
      <li><span class="ordered-number">{i+1}</span><span class="ordered-name">{value}</span>
        <div class="priority-controls">
          <button type="button" disabled={disabled||i===0} aria-label={'Выше: '+value} title="Выше" on:click={()=>move(i,-1)}>↑</button>
          <button type="button" disabled={disabled||i===values.length-1} aria-label={'Ниже: '+value} title="Ниже" on:click={()=>move(i,1)}>↓</button>
          <button type="button" {disabled} aria-label={'Удалить: '+value} title="Удалить" on:click={()=>remove(i)}>×</button>
        </div>
      </li>
    {:else}<li class="muted">Список пуст</li>{/each}
  </ol>
</section>
