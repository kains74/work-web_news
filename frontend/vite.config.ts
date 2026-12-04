import { defineConfig } from 'vite';
import { svelte } from '@sveltejs/vite-plugin-svelte';
export default defineConfig({
  plugins: [svelte({ configFile: './svelte.config.js' })],
  server: { proxy: { '/api': 'http://127.0.0.1:8000' } }
});
