import { vitePreprocess } from '@sveltejs/vite-plugin-svelte';

// Shared configuration for Vite and svelte-check.
export default {
  preprocess: vitePreprocess({ script: true })
};
