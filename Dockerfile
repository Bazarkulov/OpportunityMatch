# One container for the whole app: Next.js is built to static files, FastAPI serves them and the API.
# Render builds this on its own servers; you don't need Docker on your computer.

# 1. Build the website (frontend/out/)
FROM node:22-alpine AS website
WORKDIR /frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
# Empty = call the API on the same address the website is served from.
ENV NEXT_PUBLIC_API_URL=""
RUN npm run build

# 2. Python API, which also serves the website
FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY backend/ backend/
COPY data/ data/
COPY scripts/ scripts/
COPY --from=website /frontend/out/ frontend/out/
# Render sets PORT; 8000 when run elsewhere.
CMD ["sh", "-c", "uvicorn backend.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
