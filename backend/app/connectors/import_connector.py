from app.connectors.base import (
    RawJobItem,
    extract_experience,
    extract_legitimate_recruiter_info,
    extract_linkedin_profile_id,
    extract_salary,
)
from app.connectors.cutshort_connector import parse_cutshort_alert_html
from app.connectors.foundit_connector import parse_foundit_alert_html
from app.connectors.glassdoor_connector import parse_glassdoor_alert_html
from app.connectors.hirist_connector import parse_hirist_alert_html
from app.connectors.indeed_connector import parse_indeed_alert_html
from app.connectors.instahyre_connector import parse_instahyre_alert_html
from app.connectors.linkedin_connector import parse_linkedin_alert_email_html
from app.connectors.naukri_connector import parse_naukri_alert_html
from app.connectors.wellfound_connector import parse_wellfound_alert_html


def parse_alert_email_for_source(source: str, subject: str, html_or_text: str) -> list[RawJobItem]:
    s = (source or "").lower()
    if "linkedin" in s:
        return parse_linkedin_alert_email_html(subject, html_or_text, html_or_text)
    if "naukri" in s:
        return parse_naukri_alert_html(subject, html_or_text)
    if "foundit" in s:
        return parse_foundit_alert_html(subject, html_or_text)
    if "indeed" in s:
        return parse_indeed_alert_html(subject, html_or_text)
    if "instahyre" in s:
        return parse_instahyre_alert_html(subject, html_or_text)
    if "cutshort" in s:
        return parse_cutshort_alert_html(subject, html_or_text)
    if "wellfound" in s:
        return parse_wellfound_alert_html(subject, html_or_text)
    if "hirist" in s:
        return parse_hirist_alert_html(subject, html_or_text)
    if "glassdoor" in s:
        return parse_glassdoor_alert_html(subject, html_or_text)
    return []


def build_manual_job_item(
    *,
    source: str,
    title: str,
    company: str,
    location: str,
    original_url: str,
    description: str,
    experience_required: str | None = None,
    salary_text: str | None = None,
    recruiter_name: str | None = None,
    recruiter_email: str | None = None,
    recruiter_linkedin: str | None = None,
    listing_kind: str = "job_listing",
    apply_method: str | None = None,
    apply_url: str | None = None,
) -> RawJobItem:
    found_email, found_li = extract_legitimate_recruiter_info(description)
    li_url = (recruiter_linkedin or "").strip() or found_li
    inferred_method = apply_method
    if not inferred_method:
        if source == "LinkedIn":
            inferred_method = "easy_apply" if "easy apply" in description.lower() else "external_ats"
        elif source == "Naukri":
            inferred_method = "portal_apply"
        else:
            inferred_method = "external_ats"

    return RawJobItem(
        source=source,
        listing_kind=listing_kind,
        apply_method=inferred_method,
        apply_url=(apply_url or "").strip() or original_url.strip(),
        title=title.strip(),
        company=company.strip(),
        location=location.strip(),
        original_url=original_url.strip(),
        description=description.strip(),
        experience_required=(experience_required or "").strip() or extract_experience(description),
        salary_text=(salary_text or "").strip() or extract_salary(description),
        recruiter_name=(recruiter_name or "").strip() or None,
        recruiter_email=(recruiter_email or "").strip() or found_email,
        recruiter_linkedin=li_url,
        poster_profile_id=extract_linkedin_profile_id(li_url),
        raw_payload={"via": "manual_or_alert_import"},
    )
