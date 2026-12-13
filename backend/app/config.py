from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


BASE_DIR = Path(__file__).resolve().parent.parent
PROJECT_ROOT = BASE_DIR.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: str = "development"  # "development" | "production"
    database_url: str = f"sqlite:///{(BASE_DIR / 'data' / 'job_automation.db').as_posix()}"

    # Authentication (strictly enforced when app_env == "production" or auth_enabled == True)
    auth_enabled: bool = False
    dashboard_admin_email: str = "rameshkrishna062@gmail.com"
    dashboard_password_hash: str = ""  # Format: pbkdf2_sha256$<iters>$<salt_hex>$<hash_hex>
    auth_secret_key: str = ""
    token_encryption_key: str = ""  # Optional 32-byte urlsafe Fernet key (defaults to derived from AUTH_SECRET_KEY)
    session_ttl_hours: int = 24

    # Public URL & CORS (supports both single-container Cloud Run and Vercel frontend -> Cloud Run API)
    public_base_url: str = "http://localhost:8000"
    frontend_public_url: str = ""  # Optional external frontend URL (e.g. Vercel HTTPS URL)
    cors_allowed_origins: str = "http://localhost:3000,http://127.0.0.1:3000"
    frontend_dist_dir: str = str(PROJECT_ROOT / "frontend" / "dist")

    gemini_api_key: str = ""
    gemini_model: str = "gemini-4-hydrogen"

    # Firecrawl Web Data API v2 (Server-side ONLY - https://docs.firecrawl.dev/)
    firecrawl_api_key: str = ""
    firecrawl_base_url: str = "https://api.firecrawl.dev/v2"

    # Gmail OAuth 2.0 (separate local dev & production Cloud Run redirect URIs; supports GCP Secret Manager JSON)
    gmail_credentials_file: str = str(BASE_DIR / "secrets" / "gmail_credentials.json")
    gmail_client_secrets_json: str = ""
    gmail_token_file: str = str(BASE_DIR / "secrets" / "gmail_token.json")
    gmail_oauth_redirect_uri: str = "http://localhost:8000/api/gmail/oauth/callback"
    gmail_oauth_redirect_uri_prod: str = ""

    # Official LinkedIn OAuth 2.0 (never stores plaintext passwords; separate local & production callbacks)
    linkedin_client_id: str = ""
    linkedin_client_secret: str = ""
    linkedin_oauth_redirect_uri: str = "http://localhost:8000/api/connections/linkedin/oauth/callback"
    linkedin_oauth_redirect_uri_prod: str = ""
    linkedin_token_file: str = str(BASE_DIR / "secrets" / "linkedin_token.json")

    naukri_api_token: str = ""

    cloud_scheduler_secret: str = "change-me-to-a-long-random-secret"
    monitoring_mode: str = "local"
    cloud_deployment_verified: bool = False
    scheduler_interval_minutes: int = 30
    public_discovery_only: bool = True  # Scope lock: disable outbound apply/DM/email & private logins

    indeed_publisher_id: str = ""
    indeed_rss_feeds: str = ""
    linkedin_job_alert_imap_enabled: bool = False
    naukri_alert_feed_urls: str = ""
    foundit_alert_feed_urls: str = ""
    instahyre_alert_feed_urls: str = ""
    cutshort_alert_feed_urls: str = ""
    wellfound_alert_feed_urls: str = ""
    hirist_alert_feed_urls: str = ""
    glassdoor_alert_feed_urls: str = ""

    excel_workbook_path: str = str(BASE_DIR / "data" / "Ramesh_AI_Job_Tracker.xlsx")
    resume_dir: str = str(BASE_DIR / "resumes")

    # Candidate constants
    candidate_name: str = "Ramesh"
    candidate_full_name: str = "Ramesh Krishna V"
    candidate_email: str = "rameshkrishna062@gmail.com"
    candidate_portfolio: str = "https://rameshvtrk.framer.ai"
    candidate_linkedin: str = "https://www.linkedin.com/in/rameshkrishna062/"
    candidate_behance: str = "https://www.behance.net/rameshkris53fb"
    expected_salary_lpa: str = "6.5-8 LPA"
    allowed_cities: tuple[str, ...] = ("Bangalore", "Bengaluru", "Chennai")
    target_positions: tuple[str, ...] = (
        "UI/UX Designer",
        "Product Designer",
        "UX Designer",
        "Senior UI/UX Designer",
        "AI Product Designer",
        "AI UX Designer",
        "UX/UI Product Designer",
    )

    @property
    def is_production(self) -> bool:
        return self.app_env.lower() == "production"

    @property
    def is_auth_required(self) -> bool:
        return self.is_production or self.auth_enabled

    @property
    def cors_origins_list(self) -> list[str]:
        return [o.strip() for o in self.cors_allowed_origins.split(",") if o.strip()]

    @property
    def effective_gmail_redirect_uri(self) -> str:
        if self.is_production:
            if self.gmail_oauth_redirect_uri_prod.strip():
                return self.gmail_oauth_redirect_uri_prod.strip()
            if self.public_base_url.startswith("https://"):
                return f"{self.public_base_url.rstrip('/')}/api/gmail/oauth/callback"
            raise ValueError(
                "Production Gmail OAuth requires PUBLIC_BASE_URL (https://...) or GMAIL_OAUTH_REDIRECT_URI_PROD."
            )
        return self.gmail_oauth_redirect_uri

    @property
    def effective_linkedin_redirect_uri(self) -> str:
        if self.is_production:
            if self.linkedin_oauth_redirect_uri_prod.strip():
                return self.linkedin_oauth_redirect_uri_prod.strip()
            if self.public_base_url.startswith("https://"):
                return f"{self.public_base_url.rstrip('/')}/api/connections/linkedin/oauth/callback"
            raise ValueError(
                "Production LinkedIn OAuth requires PUBLIC_BASE_URL (https://...) or LINKEDIN_OAUTH_REDIRECT_URI_PROD."
            )
        return self.linkedin_oauth_redirect_uri

    @property
    def effective_dashboard_url(self) -> str:
        if self.frontend_public_url.strip():
            return self.frontend_public_url.strip().rstrip("/")
        if self.is_production:
            for orig in self.cors_origins_list:
                if orig.startswith("https://"):
                    return orig.rstrip("/")
            if self.public_base_url.startswith("https://"):
                return self.public_base_url.rstrip("/")
            return "/"
        return "http://localhost:3000"

    def ensure_directories(self) -> None:
        (BASE_DIR / "data").mkdir(parents=True, exist_ok=True)
        (BASE_DIR / "secrets").mkdir(parents=True, exist_ok=True)
        Path(self.resume_dir).mkdir(parents=True, exist_ok=True)
        Path(self.excel_workbook_path).parent.mkdir(parents=True, exist_ok=True)


settings = Settings()
settings.ensure_directories()
