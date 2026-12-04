<script lang="ts">
  export let name:string;
  export let url:string|null=null;
  export let label:string|undefined=undefined;
  let href:string|null=null;
  function safeHref(value:string|null):string|null{
    if(!value||/[\s\\\u0000-\u001f\u007f]/.test(value))return null;
    try{
      const parsed=new URL(value);
      if(!['http:','https:'].includes(parsed.protocol)||!parsed.hostname||parsed.username||parsed.password)return null;
      return parsed.href;
    }catch{return null;}
  }
  $: href=safeHref(url);
</script>
{#if href}
  <a class="source-link" href={href} target="_blank" rel="noopener noreferrer" title={name}>{label||url}</a>
{:else}
  <span>{name||'Не указан'}</span>
{/if}
