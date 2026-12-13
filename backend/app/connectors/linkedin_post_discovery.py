import re
from typing import Optional

from app.connectors.base import (
    RawJobItem,
    extract_experience,
    extract_legitimate_recruiter_info,
    extract_linkedin_profile_id,
    extract_salary,
)


def classify_poster_role(
    *,
    poster_profile_url: Optional[str],
    poster_designation: Optional[str],
    post_text: str,
) -> str:
    """Distinguish between Post Author, Recruiter, Hiring Manager, and Company Page.

    Never assumes an individual post author is the hiring manager unless explicitly stated.
    """
    url_l = (poster_profile_url or "").lower()
    if "/company/" in url_l:
        return "Company Page"

    combined = f"{poster_designation or ''} {post_text or ''}".lower()
    if re.search(r"\b(hiring manager|my team|reporting to me|looking to hire for my team)\b", combined):
        return "Hiring Manager"
    if re.search(r"\b(recruiter|talent acquisition|hr|people operations|staffing|talent partner)\b", combined):
        return "Recruiter"
    return "Post Author"


def build_linkedin_post_item(
    *,
    post_url: str,
    title: str,
    company: str,
    location: str,
    description: str,
    poster_name: Optional[str] = None,
    poster_profile_url: Optional[str] = None,
    poster_designation: Optional[str] = None,
    poster_contact_info: Optional[str] = None,
    post_date: Optional[str] = None,
    experience_required: Optional[str] = None,
    salary_text: Optional[str] = None,
    original_source: str = "LinkedIn Post (Authorised Import)",
) -> RawJobItem:
    """Build a structured RawJobItem for an ordinary LinkedIn post sharing a job vacancy.

    Never invents missing profile details or bypasses LinkedIn access restrictions.
    """
    found_email, found_li = extract_legitimate_recruiter_info(description)
    clean_profile_url = (poster_profile_url or "").strip() or found_li
    profile_id = extract_linkedin_profile_id(clean_profile_url)
    role_type = classify_poster_role(
        poster_profile_url=clean_profile_url,
        poster_designation=poster_designation,
        post_text=description,
    )
    clean_contact = (poster_contact_info or "").strip() or found_email

    return RawJobItem(
        source="LinkedIn",
        listing_kind="linkedin_post",
        apply_method="direct_post",
        apply_url=post_url.strip(),
        title=title.strip(),
        company=company.strip(),
        location=location.strip(),
        original_url=post_url.strip(),
        description=description.strip(),
        experience_required=(experience_required or "").strip() or extract_experience(description),
        salary_text=(salary_text or "").strip() or extract_salary(description),
        recruiter_name=(poster_name or "").strip() or None,
        recruiter_email=found_email,
        recruiter_linkedin=clean_profile_url,
        poster_name=(poster_name or "").strip() or None,
        poster_profile_url=clean_profile_url,
        poster_profile_id=profile_id,
        poster_role_type=role_type,
        poster_designation=(poster_designation or "").strip() or None,
        poster_contact_info=clean_contact,
        post_url=post_url.strip(),
        post_date=(post_date or "").strip() or None,
        raw_payload={"via": original_source, "listing_kind": "linkedin_post"},
    )
