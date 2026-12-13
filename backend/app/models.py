from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


JOB_SOURCES = (
    "LinkedIn",
    "Naukri",
    "Foundit",
    "Indeed",
    "Instahyre",
    "Cutshort",
    "Wellfound",
    "Hirist",
    "Glassdoor",
    "Company Careers",
    "Firecrawl",
)

APPLICATION_STATUSES = (
    "New Job",
    "AI Analysed",
    "Approval Pending",
    "Approved",
    "Application Submitted",
    "Recruiter Contacted",
    "Interview Scheduled",
    "Interview Completed",
    "Rejected",
    "No Response",
    "Offer Received",
)


class CandidateProfile(Base):
    __tablename__ = "candidate_profiles"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    profile_code: Mapped[str] = mapped_column(String(32), unique=True, nullable=False)
    profile_name: Mapped[str] = mapped_column(String(120), nullable=False)
    target_role_focus: Mapped[str] = mapped_column(String(200), nullable=False)
    resume_filename: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    resume_path: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    resume_content_b64: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    resume_text: Mapped[str] = mapped_column(Text, default="", nullable=False)
    verified_summary: Mapped[str] = mapped_column(Text, default="", nullable=False)
    skills_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    tools_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    experience_years: Mapped[float] = mapped_column(Float, default=3.0, nullable=False)
    portfolio_url: Mapped[str] = mapped_column(String(300), default="https://rameshvtrk.framer.ai", nullable=False)
    source_of_truth_notes: Mapped[str] = mapped_column(Text, default="", nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class JobPosting(Base):
    __tablename__ = "job_postings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    job_id: Mapped[str] = mapped_column(String(32), unique=True, index=True, nullable=False)
    dedup_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    external_id: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    source: Mapped[str] = mapped_column(String(50), index=True, nullable=False)
    listing_kind: Mapped[str] = mapped_column(String(32), default="job_listing", nullable=False)  # job_listing | linkedin_post
    apply_method: Mapped[str] = mapped_column(String(32), default="external_ats", nullable=False)  # easy_apply | external_ats | portal_apply | direct_post
    apply_url: Mapped[Optional[str]] = mapped_column(String(1000), nullable=True)
    company_website: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    required_skills: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    work_arrangement: Mapped[str] = mapped_column(String(64), default="Not disclosed", nullable=False)
    posted_date: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    source_website: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    last_checked_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    change_status: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    is_expired: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    company: Mapped[str] = mapped_column(String(255), index=True, nullable=False)
    location: Mapped[str] = mapped_column(String(255), nullable=False)
    normalized_city: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    is_remote_eligible: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    experience_required: Mapped[str] = mapped_column(String(120), default="Not specified", nullable=False)
    salary_text: Mapped[str] = mapped_column(String(120), default="Not disclosed", nullable=False)
    employment_type: Mapped[str] = mapped_column(String(64), default="Full-time", nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    original_url: Mapped[str] = mapped_column(String(1000), nullable=False)
    recruiter_name: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    recruiter_email: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    recruiter_linkedin: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    status: Mapped[str] = mapped_column(String(64), default="New Job", index=True, nullable=False)
    is_duplicate: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    discovered_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    raw_payload_json: Mapped[str] = mapped_column(Text, default="{}", nullable=False)

    match_result: Mapped[Optional["AIMatchResult"]] = relationship(
        back_populates="job", uselist=False, cascade="all, delete-orphan"
    )
    application: Mapped[Optional["ApplicationRecord"]] = relationship(
        back_populates="job", uselist=False, cascade="all, delete-orphan"
    )
    linkedin_draft: Mapped[Optional["LinkedInDMDraft"]] = relationship(
        back_populates="job", uselist=False, cascade="all, delete-orphan"
    )
    gmail_draft: Mapped[Optional["GmailDraft"]] = relationship(
        back_populates="job", uselist=False, cascade="all, delete-orphan"
    )
    linkedin_post: Mapped[Optional["LinkedInJobPost"]] = relationship(
        back_populates="job", uselist=False, cascade="all, delete-orphan"
    )


class LinkedInJobPost(Base):
    __tablename__ = "linkedin_job_posts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    post_id: Mapped[str] = mapped_column(String(32), unique=True, index=True, nullable=False)
    job_id: Mapped[str] = mapped_column(String(32), ForeignKey("job_postings.job_id"), unique=True, nullable=False)
    poster_name: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    poster_profile_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    poster_profile_id: Mapped[Optional[str]] = mapped_column(String(160), nullable=True)
    poster_role_type: Mapped[str] = mapped_column(String(64), default="Post Author", nullable=False)  # Post Author | Recruiter | Hiring Manager | Company Page
    poster_designation: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    poster_contact_info: Mapped[Optional[str]] = mapped_column(String(300), nullable=True)
    post_url: Mapped[str] = mapped_column(String(1000), nullable=False)
    post_date: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    company: Mapped[str] = mapped_column(String(255), nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    location: Mapped[str] = mapped_column(String(255), nullable=False)
    normalized_city: Mapped[str] = mapped_column(String(64), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    original_source: Mapped[str] = mapped_column(String(120), default="LinkedIn Post", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    job: Mapped["JobPosting"] = relationship(back_populates="linkedin_post")


class AIMatchResult(Base):
    __tablename__ = "ai_match_results"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    job_id: Mapped[str] = mapped_column(String(32), ForeignKey("job_postings.job_id"), unique=True, nullable=False)
    profile_01_score: Mapped[int] = mapped_column(Integer, nullable=False)
    profile_02_score: Mapped[int] = mapped_column(Integer, nullable=False)
    recommended_profile: Mapped[str] = mapped_column(String(32), nullable=False)
    best_score: Mapped[int] = mapped_column(Integer, index=True, nullable=False)
    classification: Mapped[str] = mapped_column(String(64), nullable=False)
    breakdown_json: Mapped[str] = mapped_column(Text, default="{}", nullable=False)
    matching_strengths: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    missing_gaps: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    reasoning: Mapped[str] = mapped_column(Text, default="", nullable=False)
    engine_used: Mapped[str] = mapped_column(String(64), default="gemini-4-hydrogen", nullable=False)
    analyzed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    job: Mapped["JobPosting"] = relationship(back_populates="match_result")


class ApplicationRecord(Base):
    __tablename__ = "application_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    job_id: Mapped[str] = mapped_column(String(32), ForeignKey("job_postings.job_id"), unique=True, nullable=False)
    selected_profile_code: Mapped[str] = mapped_column(String(32), nullable=False)
    selected_resume_filename: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    portal_type: Mapped[str] = mapped_column(String(64), default="company_careers", nullable=False)
    application_url: Mapped[Optional[str]] = mapped_column(String(1000), nullable=True)
    submission_mode: Mapped[str] = mapped_column(String(64), default="manual_handoff", nullable=False)
    vacancy_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    external_confirmation_ref: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    pause_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    execution_log_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    cover_letter: Mapped[str] = mapped_column(Text, default="", nullable=False)
    form_answers_json: Mapped[str] = mapped_column(Text, default="{}", nullable=False)
    approval_status: Mapped[str] = mapped_column(String(32), default="pending", nullable=False)
    approved_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    submitted_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    follow_up_date: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    follow_up_status: Mapped[str] = mapped_column(String(64), default="Not Scheduled", nullable=False)
    notes: Mapped[str] = mapped_column(Text, default="", nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    job: Mapped["JobPosting"] = relationship(back_populates="application")


class RecruiterContact(Base):
    __tablename__ = "recruiter_contacts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    recruiter_id: Mapped[str] = mapped_column(String(32), unique=True, nullable=False)
    job_id: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    company: Mapped[str] = mapped_column(String(200), nullable=False)
    job_title: Mapped[str] = mapped_column(String(255), default="", nullable=False)
    role_type: Mapped[str] = mapped_column(String(64), default="Recruiter", nullable=False)
    designation: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    email: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    linkedin_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    public_profile_id: Mapped[Optional[str]] = mapped_column(String(160), nullable=True)
    source: Mapped[str] = mapped_column(String(64), default="Job Listing", nullable=False)
    outreach_status: Mapped[str] = mapped_column(String(64), default="Identified", nullable=False)
    last_contacted_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class LinkedInDMDraft(Base):
    __tablename__ = "linkedin_dm_drafts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    job_id: Mapped[str] = mapped_column(String(32), ForeignKey("job_postings.job_id"), unique=True, nullable=False)
    recruiter_name: Mapped[str] = mapped_column(String(200), nullable=False)
    company: Mapped[str] = mapped_column(String(200), nullable=False)
    linkedin_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    poster_profile_id: Mapped[Optional[str]] = mapped_column(String(160), nullable=True)
    post_url: Mapped[Optional[str]] = mapped_column(String(1000), nullable=True)
    recommended_profile: Mapped[str] = mapped_column(String(32), default="PROFILE_01", nullable=False)
    job_title: Mapped[str] = mapped_column(String(255), nullable=False)
    message_body: Mapped[str] = mapped_column(Text, nullable=False)
    approval_status: Mapped[str] = mapped_column(String(32), default="pending", nullable=False)  # pending | approved | rejected
    approved_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    send_method: Mapped[str] = mapped_column(String(32), default="manual_copy", nullable=False)
    sent_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    status: Mapped[str] = mapped_column(String(64), default="Draft", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    job: Mapped["JobPosting"] = relationship(back_populates="linkedin_draft")


class GmailDraft(Base):
    __tablename__ = "gmail_drafts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    job_id: Mapped[str] = mapped_column(String(32), ForeignKey("job_postings.job_id"), unique=True, nullable=False)
    to_email: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    subject: Mapped[str] = mapped_column(String(300), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    resume_filename: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    gmail_draft_id: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    gmail_message_id: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    approval_status: Mapped[str] = mapped_column(String(32), default="pending", nullable=False)
    status: Mapped[str] = mapped_column(String(64), default="Approval Pending", nullable=False)
    approved_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    sent_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    error_detail: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    job: Mapped["JobPosting"] = relationship(back_populates="gmail_draft")


class PortalConnection(Base):
    __tablename__ = "portal_connections"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    portal_code: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)  # linkedin | naukri | company_careers
    display_name: Mapped[str] = mapped_column(String(120), nullable=False)
    connection_status: Mapped[str] = mapped_column(String(64), default="Not Connected", nullable=False)
    auth_method: Mapped[str] = mapped_column(String(160), default="OAuth 2.0", nullable=False)
    account_label: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    account_email: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    permissions_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    permission_details_json: Mapped[str] = mapped_column(Text, default="{}", nullable=False)
    encrypted_token_blob: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    token_expires_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    last_checked_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    limitations_note: Mapped[str] = mapped_column(Text, default="", nullable=False)
    health_status: Mapped[str] = mapped_column(String(64), default="standby", nullable=False)
    last_connected_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class MonitoringLog(Base):
    __tablename__ = "monitoring_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    run_id: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    source: Mapped[str] = mapped_column(String(64), nullable=False)
    trigger_type: Mapped[str] = mapped_column(String(32), default="manual", nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    jobs_found: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    new_jobs: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    duplicates_skipped: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    rejected_location: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    expired_jobs: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    duration_ms: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    message: Mapped[str] = mapped_column(Text, default="", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)


class FirecrawlRequestLog(Base):
    __tablename__ = "firecrawl_request_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    run_id: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    endpoint: Mapped[str] = mapped_column(String(64), nullable=False)  # /v2/search | /v2/scrape | /v2/map | /v2/crawl
    target_url: Mapped[Optional[str]] = mapped_column(String(1000), nullable=True)
    query: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False)  # success | failed | blocked_standby | skipped_restricted
    http_status: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    credits_used: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    jobs_discovered: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    jobs_extracted: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    duplicates_skipped: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)


class SystemSetting(Base):
    __tablename__ = "system_settings"

    key: Mapped[str] = mapped_column(String(120), primary_key=True)
    value: Mapped[str] = mapped_column(Text, default="", nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class DuplicateJobRecord(Base):
    __tablename__ = "duplicate_jobs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    dedup_hash: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    matched_job_id: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    source: Mapped[str] = mapped_column(String(50), nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    company: Mapped[str] = mapped_column(String(255), nullable=False)
    location: Mapped[str] = mapped_column(String(255), default="", nullable=False)
    original_url: Mapped[str] = mapped_column(String(1000), nullable=False)
    apply_url: Mapped[Optional[str]] = mapped_column(String(1000), nullable=True)
    duplicate_reason: Mapped[str] = mapped_column(String(160), default="Duplicate URL / Hash", nullable=False)
    detected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
