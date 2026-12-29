FROM node:24-bookworm-slim AS ui
WORKDIR /ui
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
ENV VITE_USE_MOCK=false VITE_API_BASE_URL=/api/v1 VITE_ASSET_REVIEW=true VITE_ASSET_REVIEW_DB=true
RUN npm run build

FROM python:3.13-slim-bookworm
RUN apt-get update && apt-get install -y --no-install-recommends libexpat1 libgomp1 && rm -rf /var/lib/apt/lists/*
WORKDIR /srv
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app/ app/
COPY audit/ audit/
COPY security/ security/
COPY migrations/ migrations/
COPY alembic.ini .
COPY cloud/ cloud/
COPY --from=ui /ui/dist/ web/
USER 10001:10001
CMD ["python","-m","cloud.start"]
