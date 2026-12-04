FROM node:22-alpine AS frontend
WORKDIR /build
COPY frontend/package.json ./
RUN npm install --include=dev --no-audit --no-fund
COPY frontend/ ./
RUN npm ls svelte @sveltejs/vite-plugin-svelte vite svelte-check typescript --depth=0
RUN npm run check
RUN npm run build
FROM nginx:alpine
COPY nginx/default.conf /etc/nginx/conf.d/default.conf
COPY --from=frontend /build/dist /usr/share/nginx/html
