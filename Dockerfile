# Stage 1: Build React + Tailwind production bundle
FROM node:22-alpine AS frontend-builder
WORKDIR /build/frontend
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

# Stage 2: FastAPI production server serving API + built SPA
FROM python:3.12-slim
WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    APP_ENV=production \
    AUTH_ENABLED=true \
    FRONTEND_DIST_DIR=/app/frontend/dist \
    PORT=8080

COPY backend/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

COPY backend/app ./app
COPY backend/resumes/.gitkeep ./resumes/.gitkeep
COPY --from=frontend-builder /build/frontend/dist ./frontend/dist

RUN mkdir -p /app/resumes /app/data /app/secrets

EXPOSE 8080

CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8080} --proxy-headers --forwarded-allow-ips='*'"]
