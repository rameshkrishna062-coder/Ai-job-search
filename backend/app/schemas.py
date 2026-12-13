from typing import Optional
from pydantic import BaseModel, Field


class JobImportManualRequest(BaseModel):
    source: str = Field(..., description="LinkedIn | Naukri | Foundit | Indeed | Company Careers")
    title: str
    company: str
    location: str
    original_url: str
    description: str
    experience_required: Optional[str] = None
    salary_text: Optional[str] = None
    recruiter_name: Optional[str] = None
    recruiter_email: Optional[str] = None
    recruiter_linkedin: Optional[str] = None


class AlertEmailImportRequest(BaseModel):
    source: str
    subject: str = "Job Alert Email"
    html_or_text: str


class JobStatusUpdateRequest(BaseModel):
    status: str
    notes: Optional[str] = None


class ApplicationApprovalRequest(BaseModel):
    decision: str = Field(..., pattern="^(approve|reject|mark_submitted)$")
    cover_letter: Optional[str] = None
    notes: Optional[str] = None
    follow_up_date: Optional[str] = None


class LinkedInDMUpdateRequest(BaseModel):
    recruiter_name: Optional[str] = None
    linkedin_url: Optional[str] = None
    message_body: Optional[str] = None
    status: Optional[str] = None


class GmailDraftUpdateRequest(BaseModel):
    to_email: Optional[str] = None
    subject: Optional[str] = None
    body: Optional[str] = None


class RecruiterCreateRequest(BaseModel):
    job_id: Optional[str] = None
    name: str
    company: str
    job_title: str = ""
    email: Optional[str] = None
    linkedin_url: Optional[str] = None
    source: str = "Manual Entry"


class LinkedInPostImportRequest(BaseModel):
    post_url: str
    title: str
    company: str
    location: str
    description: str
    poster_name: Optional[str] = None
    poster_profile_url: Optional[str] = None
    poster_designation: Optional[str] = None
    poster_contact_info: Optional[str] = None
    post_date: Optional[str] = None
    experience_required: Optional[str] = None
    salary_text: Optional[str] = None


class NaukriConnectRequest(BaseModel):
    account_label: Optional[str] = None
    account_email: Optional[str] = None
    api_token: Optional[str] = None


class ApplicationConfirmSubmitRequest(BaseModel):
    confirmation_ref: str
    notes: Optional[str] = None


class SettingsUpdateRequest(BaseModel):
    ai_matching_enabled: Optional[bool] = None
    gemini_api_key: Optional[str] = None
    firecrawl_api_key: Optional[str] = None
    firecrawl_watch_urls: Optional[list[str]] = None
    naukri_alert_feed_urls: Optional[str] = None
    foundit_alert_feed_urls: Optional[str] = None
    indeed_rss_feeds: Optional[str] = None
    instahyre_alert_feed_urls: Optional[str] = None
    cutshort_alert_feed_urls: Optional[str] = None
    wellfound_alert_feed_urls: Optional[str] = None
    hirist_alert_feed_urls: Optional[str] = None
    glassdoor_alert_feed_urls: Optional[str] = None
    company_career_boards: Optional[str] = None
    scheduler_interval_minutes: Optional[int] = None
    source_intervals: Optional[dict[str, int]] = None


class DiscoveryTriggerRequest(BaseModel):
    sources: Optional[list[str]] = None


class SystemActivateRequest(BaseModel):
    confirmation_phrase: str


class LoginRequest(BaseModel):
    email: str
    password: str

