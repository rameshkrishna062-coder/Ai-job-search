# Deploy Full-Stack Ramesh AI Job Search Automation + Worker + Paused Cloud Scheduler to Google Cloud Run (STANDBY MODE)
param(
  [Parameter(Mandatory=$true)][string]$ProjectId,
  [string]$Region = "us-central1",
  [string]$ServiceName = "ramesh-job-automation",
  [string]$WorkerJobName = "ramesh-job-worker",
  [string]$SchedulerJobName = "ramesh-job-discovery-tick",
  [Parameter(Mandatory=$true)][string]$DatabaseUrl,
  [Parameter(Mandatory=$true)][string]$GeminiApiKey,
  [Parameter(Mandatory=$true)][string]$DashboardPasswordHash,
  [Parameter(Mandatory=$true)][string]$AuthSecretKey,
  [Parameter(Mandatory=$true)][string]$SchedulerSecret,
  [string]$FirecrawlApiKey = "",
  [string]$LinkedInClientId = "",
  [string]$LinkedInClientSecret = "",
  [string]$GmailClientSecretsFile = "",
  [string]$TokenEncryptionKey = "",
  [string]$AdminEmail = "rameshkrishna062@gmail.com",
  [string]$CorsOrigins = "",
  [string]$FrontendPublicUrl = ""
)

$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)

function Upsert-GcpSecret([string]$Name, [string]$Value) {
  if ([string]::IsNullOrWhiteSpace($Value)) { return $false }
  $exists = gcloud secrets list --filter="name:$Name" --format="value(name)" 2>$null
  if (-not $exists) {
    $Value | gcloud secrets create $Name --data-file=- | Out-Null
  } else {
    $Value | gcloud secrets versions add $Name --data-file=- | Out-Null
  }
  return $true
}

gcloud config set project $ProjectId
gcloud services enable run.googleapis.com cloudbuild.googleapis.com cloudscheduler.googleapis.com secretmanager.googleapis.com

# 1. Push sensitive API keys & OAuth credentials strictly to GCP Secret Manager (never GitHub)
Upsert-GcpSecret "RAMESH_DATABASE_URL" $DatabaseUrl | Out-Null
Upsert-GcpSecret "RAMESH_GEMINI_API_KEY" $GeminiApiKey | Out-Null
Upsert-GcpSecret "RAMESH_PASSWORD_HASH" $DashboardPasswordHash | Out-Null
Upsert-GcpSecret "RAMESH_AUTH_SECRET_KEY" $AuthSecretKey | Out-Null
Upsert-GcpSecret "RAMESH_SCHEDULER_SECRET" $SchedulerSecret | Out-Null

$SecretBindings = @(
  "DATABASE_URL=RAMESH_DATABASE_URL:latest",
  "GEMINI_API_KEY=RAMESH_GEMINI_API_KEY:latest",
  "DASHBOARD_PASSWORD_HASH=RAMESH_PASSWORD_HASH:latest",
  "AUTH_SECRET_KEY=RAMESH_AUTH_SECRET_KEY:latest",
  "CLOUD_SCHEDULER_SECRET=RAMESH_SCHEDULER_SECRET:latest"
)

if (Upsert-GcpSecret "RAMESH_FIRECRAWL_API_KEY" $FirecrawlApiKey) {
  $SecretBindings += "FIRECRAWL_API_KEY=RAMESH_FIRECRAWL_API_KEY:latest"
}
if (Upsert-GcpSecret "RAMESH_LINKEDIN_CLIENT_ID" $LinkedInClientId) {
  $SecretBindings += "LINKEDIN_CLIENT_ID=RAMESH_LINKEDIN_CLIENT_ID:latest"
}
if (Upsert-GcpSecret "RAMESH_LINKEDIN_CLIENT_SECRET" $LinkedInClientSecret) {
  $SecretBindings += "LINKEDIN_CLIENT_SECRET=RAMESH_LINKEDIN_CLIENT_SECRET:latest"
}
if (Upsert-GcpSecret "RAMESH_TOKEN_ENCRYPTION_KEY" $TokenEncryptionKey) {
  $SecretBindings += "TOKEN_ENCRYPTION_KEY=RAMESH_TOKEN_ENCRYPTION_KEY:latest"
}
if ($GmailClientSecretsFile -and (Test-Path $GmailClientSecretsFile)) {
  $gmailJson = Get-Content -Raw -Path $GmailClientSecretsFile
  if (Upsert-GcpSecret "RAMESH_GMAIL_CLIENT_SECRETS_JSON" $gmailJson) {
    $SecretBindings += "GMAIL_CLIENT_SECRETS_JSON=RAMESH_GMAIL_CLIENT_SECRETS_JSON:latest"
  }
}

$SecretsArg = $SecretBindings -join ","

Push-Location $RepoRoot
try {
  # 2. Deploy Cloud Run Service in STANDBY MODE (min-instances=0 free tier eligible)
  gcloud run deploy $ServiceName `
    --source . `
    --region $Region `
    --platform managed `
    --allow-unauthenticated `
    --min-instances 0 `
    --max-instances 1 `
    --memory 512Mi `
    --set-env-vars "APP_ENV=production,AUTH_ENABLED=true,MONITORING_MODE=cloud,CLOUD_DEPLOYMENT_VERIFIED=false,GEMINI_MODEL=gemini-4-hydrogen,DASHBOARD_ADMIN_EMAIL=$AdminEmail,CORS_ALLOWED_ORIGINS=$CorsOrigins,FRONTEND_PUBLIC_URL=$FrontendPublicUrl" `
    --set-secrets $SecretsArg

  $ServiceUrl = (gcloud run services describe $ServiceName --region $Region --format "value(status.url)")
  $GmailCallback = "$ServiceUrl/api/gmail/oauth/callback"
  $LinkedInCallback = "$ServiceUrl/api/connections/linkedin/oauth/callback"

  # 3. Lock production PUBLIC_BASE_URL & HTTPS OAuth callback URLs directly to the actual Cloud Run URL
  gcloud run services update $ServiceName `
    --region $Region `
    --update-env-vars "PUBLIC_BASE_URL=$ServiceUrl,GMAIL_OAUTH_REDIRECT_URI_PROD=$GmailCallback,LINKEDIN_OAUTH_REDIRECT_URI_PROD=$LinkedInCallback" | Out-Null

  # 4. Create / update independent Cloud Run Background Worker Job (python -m app.worker)
  $ImageRef = (gcloud run services describe $ServiceName --region $Region --format "value(spec.template.spec.containers[0].image)")
  $jobExists = gcloud run jobs describe $WorkerJobName --region $Region 2>$null
  if ($LASTEXITCODE -eq 0) {
    gcloud run jobs update $WorkerJobName `
      --image $ImageRef `
      --region $Region `
      --command "python" --args="-m,app.worker" `
      --set-env-vars "APP_ENV=production,MONITORING_MODE=cloud,PUBLIC_BASE_URL=$ServiceUrl,CLOUD_DEPLOYMENT_VERIFIED=false,GEMINI_MODEL=gemini-4-hydrogen" `
      --set-secrets $SecretsArg | Out-Null
  } else {
    gcloud run jobs create $WorkerJobName `
      --image $ImageRef `
      --region $Region `
      --command "python" --args="-m,app.worker" `
      --set-env-vars "APP_ENV=production,MONITORING_MODE=cloud,PUBLIC_BASE_URL=$ServiceUrl,CLOUD_DEPLOYMENT_VERIFIED=false,GEMINI_MODEL=gemini-4-hydrogen" `
      --set-secrets $SecretsArg | Out-Null
  }

  # 5. Create (or update) Cloud Scheduler HTTP trigger targeting /api/monitoring/cloud-tick and PAUSE immediately (STANDBY)
  $schedExists = gcloud scheduler jobs describe $SchedulerJobName --location $Region 2>$null
  if ($LASTEXITCODE -eq 0) {
    gcloud scheduler jobs update http $SchedulerJobName `
      --location $Region `
      --schedule="*/45 * * * *" `
      --uri="$ServiceUrl/api/monitoring/cloud-tick" `
      --http-method=POST `
      --update-headers="X-Scheduler-Secret=$SchedulerSecret" | Out-Null
  } else {
    gcloud scheduler jobs create http $SchedulerJobName `
      --location $Region `
      --schedule="*/45 * * * *" `
      --uri="$ServiceUrl/api/monitoring/cloud-tick" `
      --http-method=POST `
      --headers="X-Scheduler-Secret=$SchedulerSecret" | Out-Null
  }
  gcloud scheduler jobs pause $SchedulerJobName --location $Region | Out-Null
}
finally {
  Pop-Location
}

Write-Host ""
Write-Host "Deployed Secure HTTPS Dashboard URL : $ServiceUrl"
Write-Host "Cloud Run Background Worker Job     : $WorkerJobName (python -m app.worker)"
Write-Host "Cloud Scheduler Job                 : $SchedulerJobName (PAUSED IN STANDBY)"
Write-Host "Production Gmail Callback URI       : $GmailCallback"
Write-Host "Production LinkedIn Callback URI    : $LinkedInCallback"
Write-Host "IMPORTANT: System remains in STANDBY MODE. Do NOT resume Cloud Scheduler until explicit final approval."
