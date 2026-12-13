#!/usr/bin/env bash
# Deploy Full-Stack Ramesh AI Job Search Automation + Worker + Paused Cloud Scheduler
# Works directly inside Google Cloud Shell (https://shell.cloud.google.com/) in STANDBY MODE.
set -euo pipefail

PROJECT_ID="${PROJECT_ID:-887665070211}"
REGION="${REGION:-us-central1}"
SERVICE_NAME="${SERVICE_NAME:-ramesh-job-automation}"
WORKER_JOB_NAME="${WORKER_JOB_NAME:-ramesh-job-worker}"
SCHEDULER_JOB_NAME="${SCHEDULER_JOB_NAME:-ramesh-job-discovery-tick}"
ADMIN_EMAIL="${ADMIN_EMAIL:-rameshkrishna062@gmail.com}"
CORS_ORIGINS="${CORS_ORIGINS:-}"
FRONTEND_PUBLIC_URL="${FRONTEND_PUBLIC_URL:-}"

: "${DATABASE_URL:?Set DATABASE_URL (Cloud PostgreSQL postgresql+psycopg://...?sslmode=require)}"
: "${GEMINI_API_KEY:?Set GEMINI_API_KEY}"
: "${DASHBOARD_PASSWORD_HASH:?Set DASHBOARD_PASSWORD_HASH (run python -m app.hash_password)}"
: "${AUTH_SECRET_KEY:?Set AUTH_SECRET_KEY (64-char hex)}"
: "${CLOUD_SCHEDULER_SECRET:?Set CLOUD_SCHEDULER_SECRET (64-char hex)}"

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(dirname "$SCRIPT_DIR")"

upsert_secret() {
  local name="$1"
  local val="$2"
  [ -z "$val" ] && return 1
  if gcloud secrets describe "$name" >/dev/null 2>&1; then
    printf '%s' "$val" | gcloud secrets versions add "$name" --data-file=- >/dev/null
  else
    printf '%s' "$val" | gcloud secrets create "$name" --data-file=- >/dev/null
  fi
  return 0
}

gcloud config set project "$PROJECT_ID"
gcloud services enable run.googleapis.com cloudbuild.googleapis.com cloudscheduler.googleapis.com secretmanager.googleapis.com

upsert_secret "RAMESH_DATABASE_URL" "$DATABASE_URL"
upsert_secret "RAMESH_GEMINI_API_KEY" "$GEMINI_API_KEY"
upsert_secret "RAMESH_PASSWORD_HASH" "$DASHBOARD_PASSWORD_HASH"
upsert_secret "RAMESH_AUTH_SECRET_KEY" "$AUTH_SECRET_KEY"
upsert_secret "RAMESH_SCHEDULER_SECRET" "$CLOUD_SCHEDULER_SECRET"

SECRETS_ARG="DATABASE_URL=RAMESH_DATABASE_URL:latest,GEMINI_API_KEY=RAMESH_GEMINI_API_KEY:latest,DASHBOARD_PASSWORD_HASH=RAMESH_PASSWORD_HASH:latest,AUTH_SECRET_KEY=RAMESH_AUTH_SECRET_KEY:latest,CLOUD_SCHEDULER_SECRET=RAMESH_SCHEDULER_SECRET:latest"

if [ -n "${FIRECRAWL_API_KEY:-}" ] && upsert_secret "RAMESH_FIRECRAWL_API_KEY" "$FIRECRAWL_API_KEY"; then
  SECRETS_ARG="$SECRETS_ARG,FIRECRAWL_API_KEY=RAMESH_FIRECRAWL_API_KEY:latest"
fi
if [ -n "${LINKEDIN_CLIENT_ID:-}" ] && upsert_secret "RAMESH_LINKEDIN_CLIENT_ID" "$LINKEDIN_CLIENT_ID"; then
  SECRETS_ARG="$SECRETS_ARG,LINKEDIN_CLIENT_ID=RAMESH_LINKEDIN_CLIENT_ID:latest"
fi
if [ -n "${LINKEDIN_CLIENT_SECRET:-}" ] && upsert_secret "RAMESH_LINKEDIN_CLIENT_SECRET" "$LINKEDIN_CLIENT_SECRET"; then
  SECRETS_ARG="$SECRETS_ARG,LINKEDIN_CLIENT_SECRET=RAMESH_LINKEDIN_CLIENT_SECRET:latest"
fi
if [ -n "${TOKEN_ENCRYPTION_KEY:-}" ] && upsert_secret "RAMESH_TOKEN_ENCRYPTION_KEY" "$TOKEN_ENCRYPTION_KEY"; then
  SECRETS_ARG="$SECRETS_ARG,TOKEN_ENCRYPTION_KEY=RAMESH_TOKEN_ENCRYPTION_KEY:latest"
fi
if [ -n "${GMAIL_CLIENT_SECRETS_FILE:-}" ] && [ -f "${GMAIL_CLIENT_SECRETS_FILE}" ]; then
  upsert_secret "RAMESH_GMAIL_CLIENT_SECRETS_JSON" "$(cat "$GMAIL_CLIENT_SECRETS_FILE")"
  SECRETS_ARG="$SECRETS_ARG,GMAIL_CLIENT_SECRETS_JSON=RAMESH_GMAIL_CLIENT_SECRETS_JSON:latest"
fi

cd "$REPO_ROOT"
gcloud run deploy "$SERVICE_NAME" \
  --source . \
  --region "$REGION" \
  --platform managed \
  --allow-unauthenticated \
  --min-instances 0 \
  --max-instances 1 \
  --memory 512Mi \
  --set-env-vars "APP_ENV=production,AUTH_ENABLED=true,MONITORING_MODE=cloud,CLOUD_DEPLOYMENT_VERIFIED=false,GEMINI_MODEL=gemini-4-hydrogen,DASHBOARD_ADMIN_EMAIL=$ADMIN_EMAIL,CORS_ALLOWED_ORIGINS=$CORS_ORIGINS,FRONTEND_PUBLIC_URL=$FRONTEND_PUBLIC_URL" \
  --set-secrets "$SECRETS_ARG"

SERVICE_URL="$(gcloud run services describe "$SERVICE_NAME" --region "$REGION" --format 'value(status.url)')"
GMAIL_CB="$SERVICE_URL/api/gmail/oauth/callback"
LINKEDIN_CB="$SERVICE_URL/api/connections/linkedin/oauth/callback"

gcloud run services update "$SERVICE_NAME" \
  --region "$REGION" \
  --update-env-vars "PUBLIC_BASE_URL=$SERVICE_URL,GMAIL_OAUTH_REDIRECT_URI_PROD=$GMAIL_CB,LINKEDIN_OAUTH_REDIRECT_URI_PROD=$LINKEDIN_CB" >/dev/null

IMAGE_REF="$(gcloud run services describe "$SERVICE_NAME" --region "$REGION" --format 'value(spec.template.spec.containers[0].image)')"
if gcloud run jobs describe "$WORKER_JOB_NAME" --region "$REGION" >/dev/null 2>&1; then
  gcloud run jobs update "$WORKER_JOB_NAME" --image "$IMAGE_REF" --region "$REGION" \
    --command "python" --args="-m,app.worker" \
    --set-env-vars "APP_ENV=production,MONITORING_MODE=cloud,PUBLIC_BASE_URL=$SERVICE_URL,CLOUD_DEPLOYMENT_VERIFIED=false,GEMINI_MODEL=gemini-4-hydrogen" \
    --set-secrets "$SECRETS_ARG" >/dev/null
else
  gcloud run jobs create "$WORKER_JOB_NAME" --image "$IMAGE_REF" --region "$REGION" \
    --command "python" --args="-m,app.worker" \
    --set-env-vars "APP_ENV=production,MONITORING_MODE=cloud,PUBLIC_BASE_URL=$SERVICE_URL,CLOUD_DEPLOYMENT_VERIFIED=false,GEMINI_MODEL=gemini-4-hydrogen" \
    --set-secrets "$SECRETS_ARG" >/dev/null
fi

if gcloud scheduler jobs describe "$SCHEDULER_JOB_NAME" --location "$REGION" >/dev/null 2>&1; then
  gcloud scheduler jobs update http "$SCHEDULER_JOB_NAME" --location "$REGION" \
    --schedule="*/45 * * * *" --uri="$SERVICE_URL/api/monitoring/cloud-tick" \
    --http-method=POST --update-headers="X-Scheduler-Secret=$CLOUD_SCHEDULER_SECRET" >/dev/null
else
  gcloud scheduler jobs create http "$SCHEDULER_JOB_NAME" --location "$REGION" \
    --schedule="*/45 * * * *" --uri="$SERVICE_URL/api/monitoring/cloud-tick" \
    --http-method=POST --headers="X-Scheduler-Secret=$CLOUD_SCHEDULER_SECRET" >/dev/null
fi
gcloud scheduler jobs pause "$SCHEDULER_JOB_NAME" --location "$REGION" >/dev/null

echo ""
echo "Deployed Secure HTTPS Dashboard URL : $SERVICE_URL"
echo "Production Gmail Callback URI       : $GMAIL_CB"
echo "Production LinkedIn Callback URI    : $LINKEDIN_CB"
echo "Cloud Scheduler ($SCHEDULER_JOB_NAME) is PAUSED in STANDBY MODE until explicit activation."
