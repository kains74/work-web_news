FROM python:3.12-slim AS base
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /srv
# Do not inherit checkout permissions from the deployment service's umask.
COPY --chown=0:0 --chmod=0644 backend/requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt && install -d -o www-data -g www-data -m 0750 /var/lib/news && chmod 0755 /srv
# Copy application modules, not local data or credentials.
COPY --chown=0:0 --chmod=0644 backend/*.py ./
FROM base AS test
RUN pip install --no-cache-dir "httpx>=0.27,<1"
USER www-data
RUN set -eu; test "$(id -u)" = 33; tmp="$(mktemp -d)"; NEWS_DATA_DIR="$tmp" python -m unittest -v test_api; rm -rf "$tmp"; touch /tmp/api-tests-passed
FROM base AS runtime
COPY --from=test --chown=0:0 --chmod=0644 /tmp/api-tests-passed /tmp/api-tests-passed
USER www-data
# Exercise the actual final runtime image, without test dependencies or real volume.
RUN python smoke_startup.py
EXPOSE 8000
CMD ["uvicorn","main:app","--host","0.0.0.0","--port","8000"]
