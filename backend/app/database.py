from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from app.config import settings


def _build_engine():
    connect_args = {}
    if settings.database_url.startswith("sqlite"):
        connect_args = {"check_same_thread": False}
    return create_engine(
        settings.database_url,
        connect_args=connect_args,
        pool_pre_ping=True,
        future=True,
    )


engine = _build_engine()
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


def ensure_schema_columns(target_engine=None) -> None:
    """Safely add any newly introduced columns to existing SQLite/PostgreSQL tables."""
    eng = target_engine or engine
    insp = inspect(eng)
    table_cols = {
        "candidate_profiles": {
            "resume_content_b64": "TEXT",
        },
        "job_postings": {
            "listing_kind": "VARCHAR(32) NOT NULL DEFAULT 'job_listing'",
            "apply_method": "VARCHAR(32) NOT NULL DEFAULT 'external_ats'",
            "apply_url": "VARCHAR(1000)",
            "company_website": "VARCHAR(500)",
            "required_skills": "TEXT NOT NULL DEFAULT '[]'",
            "work_arrangement": "VARCHAR(64) NOT NULL DEFAULT 'Not disclosed'",
            "posted_date": "VARCHAR(64)",
            "source_website": "VARCHAR(255)",
            "last_checked_at": "DATETIME",
            "change_status": "VARCHAR(32)",
            "is_expired": "BOOLEAN NOT NULL DEFAULT 0",
        },
        "application_records": {
            "portal_type": "VARCHAR(64) NOT NULL DEFAULT 'company_careers'",
            "application_url": "VARCHAR(1000)",
            "submission_mode": "VARCHAR(64) NOT NULL DEFAULT 'manual_handoff'",
            "vacancy_verified": "BOOLEAN NOT NULL DEFAULT 0",
            "external_confirmation_ref": "VARCHAR(255)",
            "pause_reason": "TEXT",
            "execution_log_json": "TEXT NOT NULL DEFAULT '[]'",
        },
        "recruiter_contacts": {
            "role_type": "VARCHAR(64) NOT NULL DEFAULT 'Recruiter'",
            "designation": "VARCHAR(200)",
            "public_profile_id": "VARCHAR(160)",
        },
        "linkedin_dm_drafts": {
            "poster_profile_id": "VARCHAR(160)",
            "post_url": "VARCHAR(1000)",
            "recommended_profile": "VARCHAR(32) NOT NULL DEFAULT 'PROFILE_01'",
            "approval_status": "VARCHAR(32) NOT NULL DEFAULT 'pending'",
            "approved_at": "DATETIME",
            "send_method": "VARCHAR(32) NOT NULL DEFAULT 'manual_copy'",
            "sent_at": "DATETIME",
        },
        "gmail_drafts": {
            "approval_status": "VARCHAR(32) NOT NULL DEFAULT 'pending'",
        },
        "monitoring_logs": {
            "expired_jobs": "INTEGER NOT NULL DEFAULT 0",
        },
        "portal_connections": {
            "account_email": "VARCHAR(255)",
            "permission_details_json": "TEXT NOT NULL DEFAULT '{}'",
            "encrypted_token_blob": "TEXT",
            "token_expires_at": "DATETIME",
            "last_checked_at": "DATETIME",
            "error_message": "TEXT",
        },
    }
    is_postgres = eng.dialect.name == "postgresql"
    with eng.begin() as conn:
        existing_tables = set(insp.get_table_names())
        for table, cols in table_cols.items():
            if table not in existing_tables:
                continue
            existing_col_names = {c["name"] for c in insp.get_columns(table)}
            for col_name, col_def in cols.items():
                if col_name not in existing_col_names:
                    ddl = col_def
                    if is_postgres:
                        ddl = ddl.replace("DATETIME", "TIMESTAMP WITH TIME ZONE").replace("DEFAULT 0", "DEFAULT FALSE")
                    conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {col_name} {ddl}"))


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
