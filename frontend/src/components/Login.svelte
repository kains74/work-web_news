<script lang="ts">
  export let busy = false;
  export let error = '';
  export let onLogin: (login:string,password:string)=>void;
  let login='', password='';
  function submit(){onLogin(login,password);}
</script>
<main class="login"><form class="login-card" on:submit|preventDefault={submit}>
  <div class="brand"><span class="logo">◉</span> ПУЛЬС</div><p class="muted">Новости на слух</p><h1>Вход в систему</h1>
  <label>Логин<input bind:value={login} autocomplete="username" required></label>
  <label>Пароль<input type="password" bind:value={password} autocomplete="current-password" required></label>
  {#if error}<p class="error" role="alert">{error}</p>{/if}
  <button class="primary" disabled={busy} type="submit">{busy?'Вход…':'Войти'}</button><small>Среда разработки · MVP 0.5.1</small>
</form></main>
