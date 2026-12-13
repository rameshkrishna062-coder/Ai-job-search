import hashlib
import re
from dataclasses import dataclass
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse


@dataclass(frozen=True)
class LocationDecision:
    allowed: bool
    normalized_city: str  # "Bangalore" | "Chennai" | "Rejected"
    is_remote_eligible: bool
    reason: str


_BANGALORE_RE = re.compile(r"\b(bangalore|bengaluru|blr)\b", re.IGNORECASE)
_CHENNAI_RE = re.compile(r"\b(chennai|madras)\b", re.IGNORECASE)
_REMOTE_RE = re.compile(r"\b(remote|work from home|wfh|telecommute)\b", re.IGNORECASE)
_INDIA_REMOTE_ELIGIBLE_RE = re.compile(
    r"(remote\s*[-–—:(]*\s*(bangalore|bengaluru|chennai))"
    r"|((bangalore|bengaluru|chennai)[^.\n]{0,60}(remote|wfh|eligible|based))"
    r"|((remote|wfh)[^.\n]{0,60}(bangalore|bengaluru|chennai))",
    re.IGNORECASE,
)

# Cities explicitly outside allowed target locations
_OTHER_CITIES_RE = re.compile(
    r"\b(mumbai|pune|hyderabad|delhi|new delhi|gurgaon|gurugram|noida|kolkata|"
    r"ahmedabad|kochi|cochin|trivandrum|jaipur|chandigarh|indore|coimbatore|"
    r"mysore|mysuru|nagpur|surat|bhubaneswar|visakhapatnam|lucknow|"
    r"san francisco|new york|london|singapore|dubai|berlin|toronto|seattle|austin|usa|uk|europe)\b",
    re.IGNORECASE,
)


def evaluate_location(location: str, description: str = "", title: str = "") -> LocationDecision:
    """Strictly allow Bangalore/Bengaluru or Chennai only.

    Remote jobs are allowed ONLY when Bangalore or Chennai eligibility is explicitly stated.
    """
    loc_text = (location or "").strip()
    combined = f"{loc_text} {title} {description}".strip()

    has_blr_loc = bool(_BANGALORE_RE.search(loc_text))
    has_chn_loc = bool(_CHENNAI_RE.search(loc_text))
    is_remote = bool(_REMOTE_RE.search(loc_text) or _REMOTE_RE.search(title))

    if has_blr_loc and has_chn_loc:
        return LocationDecision(
            allowed=True,
            normalized_city="Bangalore",
            is_remote_eligible=is_remote,
            reason="Explicitly lists Bangalore/Bengaluru and Chennai.",
        )
    if has_blr_loc:
        return LocationDecision(
            allowed=True,
            normalized_city="Bangalore",
            is_remote_eligible=is_remote,
            reason="Located in Bangalore/Bengaluru.",
        )
    if has_chn_loc:
        return LocationDecision(
            allowed=True,
            normalized_city="Chennai",
            is_remote_eligible=is_remote,
            reason="Located in Chennai.",
        )

    # Check remote jobs that explicitly mention Bangalore or Chennai eligibility in description
    if is_remote or _REMOTE_RE.search(combined):
        if _INDIA_REMOTE_ELIGIBLE_RE.search(combined):
            city = "Bangalore" if _BANGALORE_RE.search(combined) else "Chennai"
            return LocationDecision(
                allowed=True,
                normalized_city=city,
                is_remote_eligible=True,
                reason=f"Remote position explicitly open to candidates in {city}.",
            )
        return LocationDecision(
            allowed=False,
            normalized_city="Rejected",
            is_remote_eligible=False,
            reason="Remote listing does not explicitly confirm Bangalore or Chennai eligibility.",
        )

    # Reject if another city is found or neither allowed city appears
    if _OTHER_CITIES_RE.search(loc_text):
        return LocationDecision(
            allowed=False,
            normalized_city="Rejected",
            is_remote_eligible=False,
            reason=f"Location '{loc_text}' is outside Bangalore and Chennai.",
        )

    return LocationDecision(
        allowed=False,
        normalized_city="Rejected",
        is_remote_eligible=False,
        reason=f"Location '{loc_text or 'Unspecified'}' does not match Bangalore or Chennai.",
    )


def canonicalize_url(url: str) -> str:
    if not url:
        return ""
    parsed = urlparse(url.strip())
    # Strip tracking query parameters
    filtered_qs = [
        (k, v)
        for k, v in parse_qsl(parsed.query, keep_blank_values=False)
        if not k.lower().startswith(("utm_", "ref", "trk", "fbclid", "gclid", "source"))
    ]
    cleaned = parsed._replace(query=urlencode(filtered_qs), fragment="")
    return urlunparse(cleaned).rstrip("/").lower()


def compute_dedup_hash(title: str, company: str, normalized_city: str, original_url: str = "") -> str:
    norm_title = re.sub(r"[^a-z0-9]+", " ", (title or "").lower()).strip()
    norm_company = re.sub(r"[^a-z0-9]+", " ", (company or "").lower()).strip()
    norm_city = (normalized_city or "").strip().lower()
    base = f"{norm_company}|{norm_title}|{norm_city}"
    if not norm_company or not norm_title:
        base = canonicalize_url(original_url) or base
    return hashlib.sha256(base.encode("utf-8")).hexdigest()


TARGET_ROLE_KEYWORDS = (
    "ui/ux",
    "ui ux",
    "ux/ui",
    "ux ui",
    "product designer",
    "ux designer",
    "ui designer",
    "ai product designer",
    "ai ux designer",
    "interaction designer",
    "visual designer",
    "product design",
)


def is_target_design_role(title: str) -> bool:
    t = (title or "").lower()
    return any(kw in t for kw in TARGET_ROLE_KEYWORDS)
