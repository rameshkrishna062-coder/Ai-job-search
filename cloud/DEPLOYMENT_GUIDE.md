# Cloud Hosting & 24/7 Deployment Guide (Google Cloud Run + Cloud Scheduler + Cloud Run Worker)

## 1. Architecture Overview (Zero Localhost / Laptop Dependency)
Production runs completely independently of your personal laptop using:
1. **Google Cloud Run Service (`ramesh-job-automation`)**: Serves the React dashboard + FastAPI API over managed HTTPS (`APP_ENV=production`, `AUTH_ENABLED=true`, `MONITORING_MODE=cloud`).
2. **Google Cloud Run Worker (`python -m app.worker` / Cloud Run Job `ramesh-job-worker`)**: Runs recurring job discovery independently of any local machine.
3. **Google Cloud Scheduler (`ramesh-job-discovery-tick`)**: Triggers `POST https://<CLOUD_RUN_URL>/api/monitoring/cloud-tick` with `X-Scheduler-Secret` every 45 minutes. **Created PAUSED in STANDBY MODE** and only resumed after explicit activation.
4. **Persistent Cloud PostgreSQL (Neon / Supabase / Cloud SQL)**: Stores job listings, AI match scores, application history, uploaded PDF resume bytes, settings, encrypted OAuth tokens (Gmail & LinkedIn), and monitoring logs across container restarts.
5. **Google Secret Manager**: Stores all API keys & OAuth credentials strictly server-side (`RAMESH_GEMINI_API_KEY`, `RAMESH_FIRECRAWL_API_KEY`, `RAMESH_GMAIL_CLIENT_SECRETS_JSON`, `RAMESH_LINKEDIN_CLIENT_ID`, `RAMESH_LINKEDIN_CLIENT_SECRET`, `RAMESH_DATABASE_URL`, `RAMESH_AUTH_SECRET_KEY`, `RAMESH_TOKEN_ENCRYPTION_KEY`, `RAMESH_PASSWORD_HASH`, `RAMESH_SCHEDULER_SECRET`). Never commit secrets or `.env` files to GitHub.

### Separated Module Activation Gates
- **Job Discovery Activation:** Requires configured permitted search sources + Gemini AI (`GEMINI_API_KEY`), unless AI matching is disabled (`ai_matching_enabled=false`). Independent of Gmail, LinkedIn, and Naukri.
- **Gmail Activation:** Requires Gmail OAuth 2.0 client secrets + user OAuth consent (`SystemSetting` encrypted token).
- **LinkedIn Activation:** Requires Official LinkedIn OAuth 2.0 credentials + granted scopes (`Permission Restricted` shown honestly when partner DM/jobs scopes are absent).
- **Naukri Activation:** Requires verified user-controlled browser login handoff (`Connected` / `Permission Restricted`), never plaintext passwords.
- **Application Automation:** Always requires individual explicit approval per job + verified PDF resumes.

---

## 2. Free-Tier Eligibility, Limits & Billing Requirements

| Component | Recommended Free Tier | Limits & Notes | Billing Required? |
|---|---|---|---|
| **Google Cloud Run** | Always Free Tier (`min-instances=0`, `512Mi` RAM, `us-central1`) | 2,000,000 requests/mo, 360,000 GB-sec, 180,000 vCPU-sec/mo free. | **Yes** — GCP requires a billing account attached even inside Always Free limits. |
| **Cloud PostgreSQL** | **Neon** Free Tier or **Supabase** Free Tier | Neon: 0.5 GB persistent SSL PostgreSQL (`postgresql+psycopg://...?sslmode=require`). | **No** credit card required on Neon/Supabase free tiers. |
| **Google Cloud Scheduler** | Always Free Tier | 3 free cron jobs per billing account per month. | Uses the same GCP billing account. |
| **Vercel (Optional Frontend)** | Hobby Free Tier | Optional if hosting `frontend/` separately (`VITE_API_BASE_URL=https://...run.app`). | **No** credit card required. |

---

## 3. Separate OAuth Redirect URIs (Local Dev vs Production Cloud Run)

Register **both** environments separately in Google Cloud Console & LinkedIn Developer Portal:

- **Local Development (`APP_ENV=development`):**
  - Gmail callback: `http://localhost:8000/api/gmail/oauth/callback`
  - LinkedIn callback: `http://localhost:8000/api/connections/linkedin/oauth/callback`
- **Production Cloud Run (`APP_ENV=production`):**
  - Gmail callback: `https://YOUR_CLOUD_RUN_URL/api/gmail/oauth/callback`
  - LinkedIn callback: `https://YOUR_CLOUD_RUN_URL/api/connections/linkedin/oauth/callback`

`cloud/deploy_cloud_run.ps1` automatically binds `PUBLIC_BASE_URL`, `GMAIL_OAUTH_REDIRECT_URI_PROD`, and `LINKEDIN_OAUTH_REDIRECT_URI_PROD` to your actual deployed Cloud Run HTTPS URL.

---

## 4. Prepare Secrets & Deploy in STANDBY MODE

1. Generate your PBKDF2 password hash and random 64-char secrets locally:
   ```powershell
   cd backend
   .\.venv\Scripts\python.exe -m app.hash_password
   .\.venv\Scripts\python.exe -c "import secrets; print('AUTH_SECRET_KEY=' + secrets.token_hex(32)); print('CLOUD_SCHEDULER_SECRET=' + secrets.token_hex(32))"
   ```
2. Push your code to a private GitHub repository (confirm `git status` does NOT include `.env`, `secrets/`, `*.db`, `*.xlsx`, or `*.pdf`).
3. Deploy Cloud Run service + worker job + paused Cloud Scheduler job via [`deploy_cloud_run.ps1`](deploy_cloud_run.ps1):
   ```powershell
   cd cloud
   .\deploy_cloud_run.ps1 `
     -ProjectId "YOUR_GCP_PROJECT_ID" `
     -Region "us-central1" `
     -DatabaseUrl "postgresql+psycopg://USER:PASS@YOUR_NEON_HOST/neondb?sslmode=require" `
     -GeminiApiKey "YOUR_GEMINI_API_KEY" `
     -FirecrawlApiKey "YOUR_FIRECRAWL_API_KEY" `
     -GmailClientSecretsFile "..\backend\secrets\gmail_credentials.json" `
     -LinkedInClientId "YOUR_LINKEDIN_CLIENT_ID" `
     -LinkedInClientSecret "YOUR_LINKEDIN_CLIENT_SECRET" `
     -DashboardPasswordHash "pbkdf2_sha256$310000$..." `
     -AuthSecretKey "YOUR_64_CHAR_SECRET" `
     -SchedulerSecret "YOUR_SCHEDULER_SECRET"
   ```

---

## 5. Verification & Explicit Activation Rule
1. Open your deployed HTTPS URL (`https://...run.app`) and sign in.
2. Confirm Master Control displays **`STANDBY – AUTOMATION NOT STARTED`** and **Cloud Scheduler (24/7)** shows **`Standby (Awaiting Approval & Tick)`** (never `Active`).
3. Connect Gmail OAuth (saved encrypted inside Cloud PostgreSQL so Cloud Run restarts never lose your token) and optional LinkedIn / Naukri accounts.
4. Only after you explicitly confirm activation (`"YES, I APPROVE. START THE AUTOMATION."`) in the dashboard AND resume the Cloud Scheduler job:
   ```powershell
   gcloud scheduler jobs resume ramesh-job-discovery-tick --location us-central1
   ```
   will recurring 24/7 cloud discovery run and verify **`24/7 CLOUD MONITORING ACTIVE (VERIFIED)`**.
