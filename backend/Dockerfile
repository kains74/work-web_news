FROM python:3.12-slim AS base
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /srv
COPY backend/requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt && mkdir -p /var/lib/news && chown www-data:www-data /var/lib/news
COPY backend/ ./
FROM base AS test
RUN pip install --no-cache-dir "httpx>=0.27,<1" && NEWS_DATA_DIR=/tmp/news-api-build-tests python -m unittest -v test_api && touch /tmp/api-tests-passed
FROM base
COPY --from=test /tmp/api-tests-passed /tmp/api-tests-passed
USER www-data
EXPOSE 8000
CMD ["uvicorn","main:app","--host","0.0.0.0","--port","8000"]
