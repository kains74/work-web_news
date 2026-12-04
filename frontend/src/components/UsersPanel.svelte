<script lang="ts">
  import type { Account, Role, UserCreate, UserEdit } from '../types';
  import { roleLabels } from '../types';
  export let users:Account[]=[];
  export let actor:Account;
  export let busy=false;
  export let onCreate:(body:UserCreate)=>Promise<boolean>;
  export let onEdit:(id:string,body:UserEdit)=>Promise<boolean>;
  let editing:Account|null=null, open=false, login='', password='', role:Role='User', enabled=true;
  let choices:Role[]=[];
  $: choices=actor.role==='ServerAdmin'?['User','Admin','ServerAdmin']:['User','Admin'];
  function canEdit(user:Account){return actor.role==='ServerAdmin'||user.role!=='ServerAdmin';}
  function begin(user:Account|null){
    editing=user;open=true;login=user?.login||'';role=user?.role||'User';enabled=user?.enabled??true;password='';
  }
  function cancel(){open=false;editing=null;password='';}
  async function save(){
    const ok=editing?await onEdit(editing.id,{role,enabled,...(password?{password}:{})}):await onCreate({login,role,password});
    if(ok)cancel();
  }
</script>
<section class="admin-panel">
  <div class="panel-heading"><div><strong>Учётные записи</strong><small>{users.length} пользователей</small></div><button class="primary" disabled={busy} on:click={()=>begin(null)}>+ Добавить пользователя</button></div>
  {#if open}
    <form class="user-form" on:submit|preventDefault={save}>
      <h2>{editing?'Редактирование: '+editing.login:'Новый пользователь'}</h2>
      {#if !editing}<label>Логин<input bind:value={login} required minlength="3" maxlength="64" pattern="[A-Za-z0-9_.\-]+" autocomplete="off"></label>{/if}
      <label>Роль<select bind:value={role} disabled={editing?.id===actor.id}>{#each choices as r}<option value={r}>{roleLabels[r]}</option>{/each}</select></label>
      {#if editing}<label class="check-row"><input type="checkbox" bind:checked={enabled} disabled={editing.id===actor.id}> Учётная запись активна</label>{/if}
      <label>{editing?'Новый пароль (необязательно)':'Пароль'}<input type="password" bind:value={password} required={!editing} minlength="12" maxlength="256" autocomplete="new-password"><small>Не менее 12 символов. Для сохранения прежнего пароля оставьте поле пустым.</small></label>
      <div class="actions"><button class="primary" type="submit" disabled={busy}>Сохранить</button><button type="button" disabled={busy} on:click={cancel}>Отмена</button></div>
    </form>
  {/if}
  <div class="user-list">
    {#each users as user (user.id)}
      <article class="user-row">
        <div class="user-name"><strong>{user.login}</strong>{#if user.id===actor.id}<small>Вы</small>{/if}</div>
        <span>{roleLabels[user.role]}</span>
        <span class="account-status" class:enabled={user.enabled}>{user.enabled?'Активен':'Отключён'}</span>
        <button disabled={busy||!canEdit(user)} on:click={()=>begin(user)}>Изменить</button>
      </article>
    {:else}<p class="muted">Нет пользователей</p>{/each}
  </div>
  <p class="muted">Отключение сохраняет учётную запись и избранное. Изменения роли, пароля и статуса аннулируют прежние сессии пользователя. Собственную роль и активность изменить нельзя.</p>
</section>
