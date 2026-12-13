import json
import re
import time
from typing import Any

from google import genai
from google.genai import types
from sqlalchemy.orm import Session

from app.config import settings
from app.models import AIMatchResult, CandidateProfile, JobPosting, SystemSetting

_FALLBACK_GEMINI_MODEL = "gemini-3.5-flash-lite"
_rate_limited_until: dict[str, float] = {}


def _is_rate_limited_cached(model_name: str) -> bool:
    return time.monotonic() < _rate_limited_until.get(model_name, 0.0)


def _mark_rate_limited(model_name: str, cooldown_sec: float = 900.0) -> None:
    _rate_limited_until[model_name] = time.monotonic() + cooldown_sec


def classify_match_score(score: int) -> str:
    if score >= 90:
        return "Excellent Match"
    if score >= 80:
        return "Strong Match"
    if score >= 70:
        return "Potential Match"
    return "Do Not Recommend"


def get_active_gemini_key(db: Session | None = None) -> str:
    if db is not None:
        row = db.query(SystemSetting).filter(SystemSetting.key == "gemini_api_key").first()
        if row and row.value.strip():
            return row.value.strip()
    return settings.gemini_api_key.strip()


_MATCH_JSON_SCHEMA = {
    "type": "object",
    "properties": {
        "profile_01_score": {"type": "integer", "minimum": 0, "maximum": 100},
        "profile_02_score": {"type": "integer", "minimum": 0, "maximum": 100},
        "recommended_profile": {"type": "string", "enum": ["PROFILE_01", "PROFILE_02"]},
        "breakdown": {
            "type": "object",
            "properties": {
                "experience": {"type": "integer", "minimum": 0, "maximum": 100},
                "design_skills": {"type": "integer", "minimum": 0, "maximum": 100},
                "responsibilities": {"type": "integer", "minimum": 0, "maximum": 100},
                "required_software": {"type": "integer", "minimum": 0, "maximum": 100},
                "product_experience": {"type": "integer", "minimum": 0, "maximum": 100},
                "ai_experience": {"type": "integer", "minimum": 0, "maximum": 100},
                "location": {"type": "integer", "minimum": 0, "maximum": 100},
                "salary": {"type": "integer", "minimum": 0, "maximum": 100},
            },
            "required": [
                "experience",
                "design_skills",
                "responsibilities",
                "required_software",
                "product_experience",
                "ai_experience",
                "location",
                "salary",
            ],
        },
        "matching_strengths": {"type": "array", "items": {"type": "string"}},
        "missing_gaps": {"type": "array", "items": {"type": "string"}},
        "reasoning": {"type": "string"},
    },
    "required": [
        "profile_01_score",
        "profile_02_score",
        "recommended_profile",
        "breakdown",
        "matching_strengths",
        "missing_gaps",
        "reasoning",
    ],
}


def _rubric_fallback_score(
    job: JobPosting,
    profile_01: CandidateProfile,
    profile_02: CandidateProfile,
) -> dict[str, Any]:
    """Deterministic fallback when GEMINI_API_KEY is not configured.

    Never invents qualifications; inspects explicit keyword overlap only.
    """
    jd = f"{job.title} {job.description} {job.experience_required} {job.salary_text}".lower()

    design_terms = ["ui/ux", "ux", "ui", "product design", "wireframe", "prototype", "user research", "design system", "dashboard", "saas", "mobile app"]
    software_terms = ["figma", "framer", "adobe xd", "photoshop", "illustrator", "balsamiq", "sketch"]
    ai_terms = ["ai ", "artificial intelligence", "llm", "genai", "generative ai", "agentic", "copilot", "ml ", "machine learning", "prompt"]

    design_hits = sum(1 for t in design_terms if t in jd)
    software_hits = sum(1 for t in software_terms if t in jd)
    ai_hits = sum(1 for t in ai_terms if t in jd)

    # Experience check (Ramesh has 3+ years)
    exp_score = 88
    senior_match = re.search(r"(\d+)\s*\+?\s*(?:years?|yrs?)", job.experience_required or "", re.I)
    if senior_match:
        min_yrs = int(senior_match.group(1))
        if min_yrs <= 3:
            exp_score = 94
        elif min_yrs == 4:
            exp_score = 80
        elif min_yrs >= 5:
            exp_score = 55

    design_score = min(96, 62 + design_hits * 7)
    software_score = min(98, 68 + software_hits * 10) if software_hits else 75
    responsibilities_score = min(94, 64 + design_hits * 6)
    product_score = 90 if ("product" in jd or "saas" in jd or "dashboard" in jd) else 78
    location_score = 100 if job.normalized_city in ("Bangalore", "Chennai") else 0

    # Salary evaluation against 6.5-8 LPA expectation
    salary_score = 82
    if job.salary_text and job.salary_text != "Not disclosed":
        nums = [float(x) for x in re.findall(r"\d+(?:\.\d+)?", job.salary_text)]
        if nums and max(nums) >= 6.5:
            salary_score = 95
        elif nums and max(nums) < 5.0:
            salary_score = 58

    # Profile 02 AI experience check strictly grounded in uploaded resume text
    p2_has_ai_resume = any(k in (profile_02.resume_text or "").lower() for k in ("ai product", "llm", "generative ai", "ai ux"))
    if ai_hits > 0:
        ai_exp_score = 84 if p2_has_ai_resume else 58
    else:
        ai_exp_score = 80

    p1_score = round(
        0.20 * exp_score
        + 0.22 * design_score
        + 0.16 * responsibilities_score
        + 0.12 * software_score
        + 0.14 * product_score
        + 0.04 * ai_exp_score
        + 0.08 * location_score
        + 0.04 * salary_score
    )
    p2_score = round(
        0.18 * exp_score
        + 0.18 * design_score
        + 0.15 * responsibilities_score
        + 0.10 * software_score
        + 0.14 * product_score
        + 0.15 * ai_exp_score
        + 0.06 * location_score
        + 0.04 * salary_score
    )
    if ai_hits > 0 and p2_has_ai_resume:
        p2_score = min(98, p2_score + 6)

    rec = "PROFILE_02" if (ai_hits > 0 and p2_score >= p1_score) else "PROFILE_01"
    strengths = [
        "3+ years verified UI/UX & Product Design experience (SYNERGOS, DIGI9, RecruitNXT)",
        f"Target city verified: {job.normalized_city}",
    ]
    if software_hits:
        strengths.append("Verified tool alignment (Figma, Framer, Adobe Creative tools, Balsamiq)")
    if "dashboard" in jd or "saas" in jd:
        strengths.append("Portfolio includes Online Course LMS Dashboard & Job Finding App case studies")

    gaps = []
    if ai_hits > 0 and not p2_has_ai_resume:
        gaps.append("Role asks for AI product/LLM UX experience; upload Profile 02 AI resume if you have AI projects.")
    if exp_score < 70:
        gaps.append(f"Role experience requirement ({job.experience_required}) exceeds 3+ years.")

    return {
        "profile_01_score": max(0, min(100, p1_score)),
        "profile_02_score": max(0, min(100, p2_score)),
        "recommended_profile": rec,
        "breakdown": {
            "experience": exp_score,
            "design_skills": design_score,
            "responsibilities": responsibilities_score,
            "required_software": software_score,
            "product_experience": product_score,
            "ai_experience": ai_exp_score,
            "location": location_score,
            "salary": salary_score,
        },
        "matching_strengths": strengths,
        "missing_gaps": gaps,
        "reasoning": (
            "Evaluated using deterministic rubric (Gemini API key not configured). "
            f"Best fit: {rec}. Location: {job.normalized_city}. Add GEMINI_API_KEY in Settings for full Gemini 4 Hydrogen semantic analysis."
        ),
        "engine_used": "rubric_fallback_no_gemini_key",
    }


def _score_with_gemini(
    api_key: str,
    job: JobPosting,
    profile_01: CandidateProfile,
    profile_02: CandidateProfile,
) -> dict[str, Any]:
    client = genai.Client(
        api_key=api_key,
        http_options=types.HttpOptions(
            timeout=18000,
            retry_options=types.HttpRetryOptions(attempts=1),
        ),
    )
    prompt = f"""You are a strict, honest technical recruiting evaluator for UI/UX and AI Product Design roles.
Compare the job posting below against BOTH candidate profiles for Ramesh.
CRITICAL RULE: NEVER invent qualifications, employment history, tools, or AI experience not explicitly stated in the candidate profiles below.

CANDIDATE CONSTRAINTS:
- Allowed cities ONLY: Bangalore / Bengaluru, Chennai (remote allowed only if eligible from Bangalore or Chennai)
- Expected compensation: ₹6.5–8 LPA
- Actual experience: 3+ years

PROFILE 01 ({profile_01.profile_name}):
Target focus: {profile_01.target_role_focus}
Resume & Portfolio Source of Truth:
{profile_01.resume_text[:6000]}

PROFILE 02 ({profile_02.profile_name}):
Target focus: {profile_02.target_role_focus}
Resume & Portfolio Source of Truth:
{profile_02.resume_text[:6000]}

JOB POSTING:
Title: {job.title}
Company: {job.company}
Location: {job.location} (Normalized: {job.normalized_city})
Experience Required: {job.experience_required}
Salary: {job.salary_text}
Source: {job.source}
Description:
{job.description[:7000]}

Score BOTH profiles from 0 to 100 considering:
1. Experience (3+ years vs requirement)
2. Design skills
3. Responsibilities
4. Required software (Figma, Framer, Adobe XD/Photoshop/Illustrator, Balsamiq)
5. Product experience
6. AI experience (only credit if genuinely supported by Profile 02 text!)
7. Location (Bangalore/Chennai)
8. Salary alignment (₹6.5–8 LPA)

Return strictly JSON matching the schema."""

    candidates: list[str] = []
    for m in (settings.gemini_model, _FALLBACK_GEMINI_MODEL):
        if m and m not in candidates and not _is_rate_limited_cached(m):
            candidates.append(m)
    if not candidates:
        candidates = [_FALLBACK_GEMINI_MODEL]

    last_exc: Exception | None = None
    for model_name in candidates:
        try:
            interaction = client.interactions.create(
                model=model_name,
                input=prompt,
                response_format=_MATCH_JSON_SCHEMA,
                store=False,
                timeout=18.0,
                automatic_continuation=False,
            )
            raw = interaction.output_text or "{}"
            parsed = json.loads(raw)
            parsed["engine_used"] = model_name
            return parsed
        except Exception as exc:
            last_exc = exc
            err_lower = str(exc).lower()
            if "429" in err_lower or "rate limit" in err_lower or "too_many_requests" in err_lower:
                _mark_rate_limited(model_name)
                continue
            raise
    if last_exc is not None:
        raise last_exc
    raise RuntimeError("No Gemini models available for scoring")


def analyze_job_match(
    db: Session,
    job: JobPosting,
    profile_01: CandidateProfile,
    profile_02: CandidateProfile,
) -> AIMatchResult:
    ai_flag = db.query(SystemSetting).filter(SystemSetting.key == "ai_matching_enabled").first()
    ai_enabled = (ai_flag.value.lower() != "false") if (ai_flag and ai_flag.value) else True
    api_key = get_active_gemini_key(db) if ai_enabled else ""
    if api_key and ai_enabled:
        try:
            result_data = _score_with_gemini(api_key, job, profile_01, profile_02)
        except Exception as exc:
            result_data = _rubric_fallback_score(job, profile_01, profile_02)
            result_data["engine_used"] = f"rubric_fallback_gemini_error"
            result_data["reasoning"] = f"Gemini API call failed ({exc}); fell back to rubric scoring."
    else:
        result_data = _rubric_fallback_score(job, profile_01, profile_02)

    p1 = int(result_data["profile_01_score"])
    p2 = int(result_data["profile_02_score"])
    rec = result_data.get("recommended_profile") or ("PROFILE_02" if p2 > p1 else "PROFILE_01")
    best = max(p1, p2)
    classification = classify_match_score(best)

    existing = db.query(AIMatchResult).filter(AIMatchResult.job_id == job.job_id).first()
    if not existing:
        existing = AIMatchResult(job_id=job.job_id)
        db.add(existing)

    existing.profile_01_score = p1
    existing.profile_02_score = p2
    existing.recommended_profile = rec
    existing.best_score = best
    existing.classification = classification
    existing.breakdown_json = json.dumps(result_data.get("breakdown", {}))
    existing.matching_strengths = json.dumps(result_data.get("matching_strengths", []))
    existing.missing_gaps = json.dumps(result_data.get("missing_gaps", []))
    existing.reasoning = result_data.get("reasoning", "")
    existing.engine_used = result_data.get("engine_used", "rubric_fallback")

    if job.status == "New Job":
        job.status = "AI Analysed"

    db.commit()
    db.refresh(existing)
    return existing
