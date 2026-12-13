import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Optional
from bs4 import BeautifulSoup


EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
LINKEDIN_PROFILE_RE = re.compile(r"https?://(?:www\.)?linkedin\.com/in/[A-Za-z0-9_-]+/?", re.IGNORECASE)
EXPERIENCE_RE = re.compile(
    r"(\d+\s*[-–to]+\s*\d+\s*\+?\s*(?:years?|yrs?)|"
    r"\d+\+\s*(?:years?|yrs?)|"
    r"minimum\s+\d+\s*(?:years?|yrs?))",
    re.IGNORECASE,
)
SALARY_RE = re.compile(
    r"((?:₹|INR|Rs\.?)\s*[\d,.]+\s*(?:[-–to]+\s*[\d,.]+)?\s*(?:LPA|Lakhs?|L|per\s+annum|PA)?|"
    r"\d+(?:\.\d+)?\s*[-–to]+\s*\d+(?:\.\d+)?\s*LPA)",
    re.IGNORECASE,
)


@dataclass
class RawJobItem:
    source: str
    title: str
    company: str
    location: str
    original_url: str
    description: str
    external_id: Optional[str] = None
    listing_kind: str = "job_listing"  # job_listing | linkedin_post
    apply_method: str = "external_ats"  # easy_apply | external_ats | portal_apply | direct_post
    apply_url: Optional[str] = None
    company_website: Optional[str] = None
    required_skills: list[str] = field(default_factory=list)
    work_arrangement: str = "Not disclosed"
    posted_date: Optional[str] = None
    source_website: Optional[str] = None
    experience_required: str = "Not specified"
    salary_text: str = "Not disclosed"
    employment_type: str = "Full-time"
    recruiter_name: Optional[str] = None
    recruiter_email: Optional[str] = None
    recruiter_linkedin: Optional[str] = None
    poster_name: Optional[str] = None
    poster_profile_url: Optional[str] = None
    poster_profile_id: Optional[str] = None
    poster_role_type: str = "Post Author"
    poster_designation: Optional[str] = None
    poster_contact_info: Optional[str] = None
    post_url: Optional[str] = None
    post_date: Optional[str] = None
    discovered_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    raw_payload: dict = field(default_factory=dict)


@dataclass
class ConnectorResult:
    source: str
    status: str  # "success" | "warning" | "failed" | "not_configured"
    jobs: list[RawJobItem] = field(default_factory=list)
    message: str = ""
    raw_count: int = 0


def html_to_text(html: str) -> str:
    if not html:
        return ""
    soup = BeautifulSoup(html, "html.parser")
    return re.sub(r"\s+", " ", soup.get_text(" ", strip=True)).strip()


def extract_experience(text: str) -> str:
    m = EXPERIENCE_RE.search(text or "")
    return m.group(1).strip() if m else "Not specified"


def extract_salary(text: str) -> str:
    m = SALARY_RE.search(text or "")
    return m.group(1).strip() if m else "Not disclosed"


def extract_legitimate_recruiter_info(text: str) -> tuple[Optional[str], Optional[str]]:
    """Only extract an email or LinkedIn profile URL explicitly written in the job posting.
    Never invent or guess recruiter emails or URLs.
    """
    email_match = EMAIL_RE.search(text or "")
    email = None
    if email_match:
        candidate = email_match.group(0)
        if not any(x in candidate.lower() for x in ("noreply", "no-reply", "example.com", "donotreply")):
            email = candidate

    li_match = LINKEDIN_PROFILE_RE.search(text or "")
    li_url = li_match.group(0) if li_match else None
    return email, li_url


def extract_linkedin_profile_id(url: Optional[str]) -> Optional[str]:
    if not url:
        return None
    m = re.search(r"linkedin\.com/in/([A-Za-z0-9_-]+)", url, re.IGNORECASE)
    return m.group(1) if m else None
