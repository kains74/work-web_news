FROM node:22-alpine AS frontend
WORKDIR /build
COPY frontend/package.json ./
RUN npm install --include=dev --no-audit --no-fund
COPY frontend/ ./
RUN npm ls svelte @sveltejs/vite-plugin-svelte vite svelte-check typescript --depth=0
RUN npm run check
RUN npm run build
FROM nginx:alpine
COPY --chown=0:0 --chmod=0644 nginx/default.conf /etc/nginx/conf.d/default.conf
COPY --from=frontend /build/dist /usr/share/nginx/html
# Ensure Nginx workers can read static assets regardless of source umask.
RUN find /usr/share/nginx/html -type d -exec chmod 0755 {} + && find /usr/share/nginx/html -type f -exec chmod 0644 {} + && nginx -t
